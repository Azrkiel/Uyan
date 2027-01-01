"""What a car is judged by, and how it is proved."""
import json
from dataclasses import replace

import numpy as np
import pytest
from uyan.cars import deliver, prove
from uyan.cars.car import NAMES, Built, decode, read
from uyan.cars.judge import judge
from uyan.cars.tyres import RATED
from tests.cars.made_engines import plan as with_engine

@pytest.fixture(scope='module')
def saved():
    """A car with every number halfway between its limits, as it is saved, with an air that somebody solved. It breaks many limits, and is meant to."""
    from uyan.cars.air import body
    car = Built(with_engine('w15', 'middle', 'stagger', fan=True), decode(np.full(len(NAMES), 0.5)))
    return deliver.record(car, [body(car, fast) for fast in (False, True)])


@pytest.mark.parametrize(('what', 'change', 'miss'), [('tank', 55.0, 'tank'), ('radiator', 0.25, 'cooling at top speed'), ('front_disc', 0.34, 'front brakes'), ('ply', 0.8, 'stiffness of the tub')])
def test_too_little_of_a_thing_is_seen(saved, what, change, miss):
    car = read(saved)
    before = judge(car, solved=tuple(saved['solved']))['misses'][miss]
    after = judge(replace_number(car, what, change), solved=tuple(saved['solved']))['misses'][miss]
    assert after >= before and (after > 0 or after > before)


def replace_number(car, what, value):
    return Built(car.plan, {**car.v, what: value})


def test_a_car_with_less_drag_and_the_same_downforce_is_never_judged_slower(saved):
    car, solved = read(saved), saved['solved']
    better = tuple({**s, 'drag': s['drag'] * 0.9} for s in solved)
    a, b = judge(car, solved=tuple(solved)), judge(car, solved=better)
    assert b['top'] >= a['top'] and b['back'] <= a['back'] + 1e-6 and b['lap'] <= a['lap'] + 1e-6


def test_the_proof_and_what_is_saved_of_it(saved, tmp_path):
    proof = prove.prove(saved)
    missed = {n for n, m in proof['detail']['misses'].items() if m > 0.005}
    assert missed and missed == {c['name'][0].lower() + c['name'][1:] for c in proof['checks'][:len(proof['detail']['misses'])] if not c['passed']}  # every limit it breaks is told
    low, middle, high = proof['spread']['top_kmh']
    assert low <= middle <= high and low > 250
    assert min(proof['limits'].values()) > 0 and proof['limits']['tyres'] == pytest.approx(530)
    files = deliver.write(proof, tmp_path)
    assert {n for n, _ in files} <= {'scorecard.md', *(p.name for p in tmp_path.iterdir())}
    assert read(json.loads((tmp_path / 'car.json').read_text(encoding='utf-8'))).plan == proof['car'].plan  # the file alone is enough: its engine is in it
    card = deliver.scorecard(proof)
    assert 'A prediction, not a measurement' in card and all(q.name in card for q in proof['car'].parts)
    assert '## The body in the wind' in card and len((tmp_path / 'panels.csv').read_text(encoding='utf-8').splitlines()) == len(proof['bent']['rows']) + 1
    assert '## Crash' in card and len((tmp_path / 'crash.csv').read_text(encoding='utf-8').splitlines()) > 30


def test_more_doubt_about_power_makes_a_wider_range(saved):
    car = read(saved)
    detail = judge(car, solved=tuple(saved['solved']), detail=True)
    here = prove.spread(car, detail, tries=60)
    calm = Built(car.plan, car.v)
    calm.__dict__['card'] = {**car.card, 'low': car.card['power'] * 0.999, 'high': car.card['power'] * 1.001}
    sure = prove.spread(calm, detail, tries=60)
    assert here['top_kmh'][2] - here['top_kmh'][0] >= sure['top_kmh'][2] - sure['top_kmh'][0]


def test_a_plan_is_named_in_words():
    assert 'behind the seats' in with_engine().words() and 'fan' in replace(with_engine(), fan=True).words() and 'hybrid' in replace(with_engine(), hybrid=True).words()


def test_a_long_run_of_the_air_is_averaged_over_its_last_six_tenths(tmp_path):
    from uyan.cars.flow import _average
    (tmp_path / 'system').mkdir()
    file = tmp_path / 'system/controlDict'
    file.write_text('endTime 600; deltaT 1; writeControl timeStep; writeInterval 60;\npurgeWrite 3; writeFormat ascii;\n')
    _average(tmp_path, 600)
    assert file.read_text() == 'endTime 600; deltaT 1; writeControl timeStep; writeInterval 30;\npurgeWrite 12; writeFormat ascii;\n'
