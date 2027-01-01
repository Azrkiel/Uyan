"""An engine as a person gives it: what is read and refused, one judged from its file to its page, and the docs beside what was worked out."""
import json
import re
from pathlib import Path

import numpy as np
import pytest
from uyan import bench, cli
from uyan.benches import engines
from uyan.engines import control, prove, published

ROOT = Path(__file__).resolve().parents[2]
NUMBERS = dict(bore=.092, stroke=.080, rod_ratio=1.8, ratio=10.0, speed=21.0, valve_share=.74, valve_split=.55, lift_in=.31, lift_ex=.33, open_in=250, open_ex=250, mid_in=108, mid_ex=112, length_in=.15, pipe_in=.95, length_ex=.35, pipe_ex=1.0, flare=1.15, phi=1.12, pressure=2.2)
TWIN = {'layout': {'spokes': 2, 'rows': 1, 'shafts': 1, 'gap': 90, 'kind': 'crank'}, 'turbo': True, 'fuel': 'petrol', 'grade': 'supercar', 'numbers': NUMBERS}


@pytest.fixture
def file(tmp_path):
    path = tmp_path / 'engine.json'
    path.write_text(json.dumps(TWIN), encoding='utf-8')
    return path


def test_an_engine_is_found_in_its_file_or_its_folder(file):
    assert [bench.opened(p)[0].key for p in (file, file.parent, ROOT / 'examples/engines/evolved')] == ['engine'] * 3 and bench.opened(file)[1] == TWIN


@pytest.mark.parametrize('change, says', [({'layout': 3}, 'Not an engine'), ({'numbers': {}}, 'Not an engine'), ({'numbers': {**NUMBERS, 'bore': 3}}, 'outside'), ({'duty': 'tractor'}, 'duty: one of'), ({'weights': {'beauty': 1}}, 'Weights: any of'), ({'car': {'wings': 2}}, 'wings')])
def test_an_engine_that_cannot_be_is_refused_in_words(change, says):
    with pytest.raises(bench.DesignError, match=says):
        engines.engine({**TWIN, **change}, None, lambda text: None)


def test_what_it_is_for_comes_from_its_file():
    plain, told = engines.asked(TWIN), engines.asked({**TWIN, 'power_w': 6e5, 'most_w': 1.5e6, 'engines': 2, 'weights': {'weight': 1, 'life': 3}, 'duty': 'race'})
    assert plain.power <= 1 and plain.most > 1e9 and plain.duty == 'sports'
    assert (told.power, told.most, told.engines, told.duty) == (6e5, 1.5e6, 2, 'race') and told.mix['life'] == 0.75 and engines.asked(TWIN, 'road').duty == 'road'


def test_an_engine_is_judged_saved_and_tuned(file, tmp_path, capsys, monkeypatch):
    """The whole way with a small engine: every file is there, the page holds what it needs, and other maps give another curve."""
    monkeypatch.setattr(engines, 'spark', lambda proof, two_stroke, say: [{'name': 'The coil jumps the gap', 'passed': True, 'says': ''}])
    cli.main(['test', str(file), '--out', str(tmp_path / 'made')])
    said = capsys.readouterr().out
    folder = next((tmp_path / 'made').iterdir())
    assert 'checks passed' in said and 'not ready to build' in said and 'V2, 90 degrees' in said
    assert {p.name for p in folder.iterdir()} == {'engine.html', 'scorecard.md', 'engine.json', 'tune.json', 'curve.csv', 'fuel-line.csv', 'car.csv', 'ignition.cir', 'twist.csv', 'oil.csv', 'piston-shape.csv', 'report.json'}
    page = (folder / 'engine.html').read_text(encoding='utf-8')
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S)[1])
    assert len(data['scene']['cylinders']) == 2 and len(data['tune']['power']) == len(data['tune']['spark']) and page.count('://') == 1  # the name of SVG, and no address
    twist = np.genfromtxt(folder / 'twist.csv', delimiter=',', names=True)
    assert twist['reserve_as_it_is'].min() == pytest.approx(100 / max(data['twist']['bare']), rel=0.05)
    card = (folder / 'scorecard.md').read_text(encoding='utf-8')
    for text in ('## Score: ', 'Hours to a rebuild: likely', '## How the crankshaft twists', '## How other parts ring', '## How the heat bends the parts', 'of the fuel that finds air', 'Oil keeps the shaft off its bearings'):
        assert text in card, text
    names = [c['name'] for c in json.loads((folder / 'report.json').read_text(encoding='utf-8'))['checks']]
    assert 'The crankshaft stands its own twisting at every speed' in names and 'The coil jumps the gap' in names and len(names) > 50
    tune = json.loads((folder / 'tune.json').read_text(encoding='utf-8'))
    tune['spark'] = [[x - 12 for x in row] for row in tune['spark']]
    (tmp_path / 'late.json').write_text(json.dumps(tune), encoding='utf-8')
    cli.main(['test', str(folder), '--tune', str(tmp_path / 'late.json'), '--out', str(tmp_path / 'late')])
    curve = [np.genfromtxt(next(where.iterdir()) / 'curve.csv', delimiter=',', names=True)['power_kw'].max() for where in (tmp_path / 'made', tmp_path / 'late')]
    assert curve[1] < 0.97 * curve[0]
    (tmp_path / 'late.json').write_text('{}', encoding='utf-8')
    assert cli.main(['test', str(folder), '--tune', str(tmp_path / 'late.json'), '--out', str(tmp_path / 'no')]) == 2


def test_the_coil_jumps_in_the_circuit_engine():
    import os
    if not os.environ.get('UYAN_CIRCUIT_ENGINE'):
        pytest.skip('needs the circuit engine')
    from uyan.circuits.engine import Engine, find
    assert all(c['passed'] for rpm in (900.0, 8000.0) for c in control.check_coil(Engine(find()).run, rpm=rpm))


def test_the_docs_say_what_was_worked_out_for_real_engines(capsys):
    rows, lasting = (json.loads(Path(published.__file__).with_name(name).read_text(encoding='utf-8')) for name in ('checked.json', 'checked_life.json'))
    docs = {name: (ROOT / 'docs/engines' / name).read_text(encoding='utf-8') for name in ('checked.md', 'engine.md', 'life.md')}
    assert published.table(rows) in docs['checked.md'] and published.life_table(lasting) in docs['life.md']
    for name, key in (('engine.md', 'power'), ('life.md', 'hours')):
        r = prove.band()[key]
        assert f'{r["low"]:.2f} to {r["high"]:.2f} times' in docs[name].replace('\n', ' ')
    assert cli.main(['compare', 'engine']) == 0 and all(r['name'] in capsys.readouterr().out for r in rows[:1])
