"""A CO2 dragster for a contest, from the ``race-car.json`` that Mirum saved."""
from __future__ import annotations

import json
from pathlib import Path

from ..bench import Bench, DesignError, Report

FASTEST_KNOWN = Path(__file__).parents[1] / 'dragsters/race/cars/2025.json'


def knows(design) -> bool:
    return isinstance(design, dict) and isinstance(design.get('car'), dict) and {'season', 'stations', 'front', 'rear'} <= set(design['car'])


def known(design):
    """The car in a design; refused in words when it is none or has no sizes that can be worked out."""
    import numpy as np

    from ..air.law import LawError
    from ..dragsters.race.car import CarSpec
    from ..dragsters.race.rules import SEASONS
    try:
        car = CarSpec.read(design['car'])
        if car.season not in SEASONS:
            raise DesignError(f'season: one of {", ".join(SEASONS)}')
        sizes, weight = car.sizes(), car.weigh()
    except LawError as exc:
        raise DesignError(str(exc)) from None
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, ZeroDivisionError) as exc:
        if isinstance(exc, DesignError):
            raise
        raise DesignError(f'Not a race car that Mirum saved: {type(exc).__name__} {exc}') from None
    if not all(np.isfinite(float(v)) for v in (*sizes.values(), weight['mass_g'], weight['x'], weight['z'])):
        raise DesignError('Not a race car that Mirum saved: some of its sizes cannot be worked out')
    return car


def co2_car(design: dict, folder, say, *, beat: float | None = None) -> Report:
    from ..dragsters.race import deliver
    from ..dragsters.race.score import standing
    car = known(design)
    say('Working out the air, the balance and 4,000 races')
    found = deliver.card(car, beat=beat)
    if found['time_s'] != found['time_s']:
        raise DesignError('This car does not arrive at the end of the track')
    rules, s = car.judge(), found['spread']
    found['rules'], front = rules, standing(car)
    checks = [{'name': r['says'], 'passed': r['passed'], 'says': f'{r["value"]} {r["unit"]}'.strip() + ('' if r['low'] is None else f', at least {r["low"]:g}') + ('' if r['high'] is None else f', at most {r["high"]:g}')} for r in rules]
    checks += [{'name': 'It stands on all four wheels with a full cartridge', 'passed': front > 0.02, 'says': f'{front:.0%} of the weight on the front wheels'},
               {'name': 'All four wheels stay on the track for the whole race', 'passed': min(found['least_front_n'], found['least_rear_n']) > 0, 'says': f'{found["least_front_n"]:.2f} N in front and {found["least_rear_n"]:.2f} N behind at the least'}]
    facts = [('Time over 20 m', f'{found["time_s"]:.3f} s, likely {s["low_s"]:.3f} to {s["high_s"]:.3f} s'), ('Top speed', f'{found["top_speed_m_s"]:.1f} m/s'), ('Mass without cartridge', f'{found["mass_g"]:.1f} g, and {found["rolling_mass_g"]:.1f} g more from turning wheels'), ('Drag at 20 m/s', f'{found["drag_n_at_20"]:.3f} N, from a {found["air_from"]}'), ('Lift at 20 m/s', f'{found["lift_n_at_20"]:+.3f} N')]
    if beat is not None:
        facts.append((f'Against {beat:g} s', f'faster in {s["races_won"]:.1%} of 4,000 simulated races'))
    if folder:
        (folder / 'race-car.json').write_text(json.dumps({'car': car.record(), 'score': found}, indent=1, allow_nan=False) + '\n', encoding='utf-8')
        (folder / 'scorecard.md').write_text(deliver.text(found), encoding='utf-8')
    note = 'The time is a prediction. The cartridge, the track and the finish of a real car decide the last hundredths, and only a race shows them. The sizes are those of the plan; Mirum measures them again on the finished solids.'
    return Report(f'CO2 race car, rules of {car.season}', facts, checks, ' '.join(filter(None, (note, found['unsure']))), data=found, files=[('scorecard.md', 'every number, rule and weight'), ('race-car.json', 'the car as numbers, to change and test again')] if folder else [])


BENCHES = [Bench('co2-car', 'CO2 race car', 'How fast a CO2 dragster goes down its 20 m, how sure that is, and whether it keeps to the rules of its season.', co2_car, knows, files=('race-car.json',), example={'car': json.loads(FASTEST_KNOWN.read_text(encoding='utf-8'))['car']},
                 options=(('--beat', {'type': float, 'metavar': 'SECONDS', 'help': 'a time to race it against'}),))]
