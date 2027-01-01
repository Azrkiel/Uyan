"""A car as a person gives it: what is read and refused, one judged from its file to its tables, and its wiring in the circuit engine."""
import copy
import json
import os
import re
from pathlib import Path

import pytest
from uyan import bench, cli
from uyan.benches import cars
from uyan.cars import published
from uyan.cars.car import Plan, read

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'examples/cars/plain/car.json'
PLAIN = json.loads(FILE.read_text(encoding='utf-8'))


def quiet(text):
    pass


def test_a_car_is_found_in_its_file_or_its_folder():
    assert [bench.opened(p)[0].key for p in (FILE, FILE.parent)] == ['car'] * 2


@pytest.mark.parametrize('change, says', [({'plan': {}}, 'Not a car'), ({'engine': 'steam'}, 'Not an engine'), ({'numbers': {**PLAIN['numbers'], 'wide': 9}}, 'outside'), ({'plan': {**PLAIN['plan'], 'place': 'roof'}}, 'does not know')])
def test_a_car_that_cannot_be_is_refused_in_words(change, says):
    with pytest.raises(bench.DesignError, match=says):
        cars.car({**copy.deepcopy(PLAIN), **change}, None, quiet)


def test_a_car_without_its_engines_numbers_says_what_is_missing():
    with pytest.raises(bench.DesignError, match='--engine'):
        cars.car({k: v for k, v in PLAIN.items() if k != 'engine'}, None, quiet)


def test_a_car_is_judged_from_its_file(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cars, 'wiring', lambda say: (None, 'no circuits today'))
    assert cli.main(['test', str(FILE), '--out', str(tmp_path)]) == 1  # the plain car breaks limits, and that is told
    said = capsys.readouterr().out
    folder = next(tmp_path.iterdir())
    card = (folder / 'scorecard.md').read_text(encoding='utf-8')
    for name in ('car.json', 'weights.csv', 'wiring.csv', 'wiring.cir', 'lap.csv', 'suspension.csv', 'crash.csv', 'panels.csv', 'report.json'):
        assert (folder / name).stat().st_size > 100 and name in said
    assert '| **no** |' in card and 'A prediction, not a measurement' in card and 'no circuits today' in said
    again = json.loads((folder / 'car.json').read_text(encoding='utf-8'))
    assert cars.knows(again) and read(again).plan == read(PLAIN).plan and isinstance(read(again).plan, Plan)


def test_another_engine_goes_into_a_given_car(tmp_path):
    data = copy.deepcopy(PLAIN['engine'])
    data['numbers']['bore'] *= 0.97
    path = tmp_path / 'engine.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    engine = cars.other_engine(path)
    assert engine.key == 'w15' and cars.other_engine(tmp_path).card is engine.card
    for text, says in (('{"layout": 3}', 'engine.json: Not an engine'), ('no', 'is not an engine')):
        path.write_text(text, encoding='utf-8')
        with pytest.raises(bench.DesignError, match=says):
            cars.other_engine(path)
    with pytest.raises(bench.DesignError, match='cannot be read'):
        cars.other_engine(tmp_path / 'nothing.json')


def test_3d_air_is_asked_for_only_where_there_is_a_solver(monkeypatch):
    monkeypatch.setattr(cars.shutil, 'which', lambda name: None)
    assert cars.solver(2, quiet) is None
    with pytest.raises(bench.DesignError, match='OpenFOAM'):
        cars.car(PLAIN, None, quiet, air=True)


def test_the_wiring_works_in_the_circuit_engine():
    if not os.environ.get('UYAN_CIRCUIT_ENGINE'):
        pytest.skip('needs the circuit engine')
    from uyan.cars.wires import check
    from uyan.circuits.engine import Engine, find
    checks, found = check(read(PLAIN), Engine(find()).run)
    assert all(c['passed'] for c in checks), checks
    assert 9 < found['starter_volts'] < 13


def test_the_docs_say_what_the_simulator_gives_for_real_cars(capsys):
    """Every row of the table in docs/cars/checked.md but the laps of real tracks, whose lines are not here."""
    page = (ROOT / 'docs/cars/checked.md').read_text(encoding='utf-8').replace('−', '-')
    rows = {(a.strip(), b.strip().lower()): float(c) for a, b, c in re.findall(r'^\| ([^|]+) \| ([^|]+) \| ([\d.]+) \| [\d.]+ \|', page, re.M) if 'Lap of' not in b}
    found = {(real.name, what.lower()): x[0] for real in published.CARS for what, x in published.compare(real).items() if x[1] is not None}
    assert set(rows) == set(found) and all(found[k] == pytest.approx(rows[k], abs=0.11) for k in rows)
    assert cli.main(['compare', 'car']) == 0 and 'Rimac Nevera' in capsys.readouterr().out
