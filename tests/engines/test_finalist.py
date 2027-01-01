"""What a finished engine has to stand, and what is saved of it: scene and page."""
import functools
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from uyan.engines import engine, evolve, prove, scene
from uyan.engines.layout import Layout
from tests.hypothesis_profiles import examples

PAGE = Path(engine.__file__).with_name('engine.html')
KINDS = [Layout(2, 4, gap=90), Layout(3, 5, gap=60), Layout(2, 2, 2, gap=180), Layout(1, 4, 2), Layout(7, 1), Layout(5, 1, kind='ring'), Layout(4, 1, kind='ring'), Layout(1, 3, 2, kind='opposed')]


@functools.lru_cache
def sample(q, u=0.5):
    b = engine.Brief(power=50e3)
    v = engine.decode(np.full((1, len(engine.OPEN[q.kind])), u), q, b, True)
    return v, b, engine.judge(v, q, True, b, fuel=0, cycles=2, detail=True)


# ---- growing

@settings(max_examples=examples(100))
@given(st.lists(st.floats(-5, 5), min_size=1, max_size=8))
def test_points_are_mirrored_into_the_cube(x):
    y = evolve.fold(np.array(x))
    assert np.all((y >= 0) & (y <= 1)) and evolve.fold(y) == pytest.approx(y)


def test_the_strategy_finds_a_bent_valley():
    """Rosenbrock's valley, a usual trial: its lowest point lies at the end of a curved floor."""
    walk = evolve.Evolution(np.full(4, 0.2), sigma=0.2, many=16, seed=3)
    for _ in range(260):
        x = walk.ask() * 2
        walk.tell(np.sum(100 * (x[:, 1:] - x[:, :-1] ** 2) ** 2 + (1 - x[:, :-1]) ** 2, axis=1))
    assert walk.best * 2 == pytest.approx(np.ones(4), abs=0.02) and walk.spread < 0.02


# ---- proving

def test_the_range_of_real_engines_is_a_range():
    b = prove.band()
    assert set(b) >= {'power', 'mass', 'per_kg', 'hours'}
    for name, x in b.items():
        assert 0.4 < x['low'] < x['middle'] < x['high'] < 1.6
        assert x['engines'] >= (7 if name == 'hours' else 8)  # of the ten with published hours, seven have a planned rebuild; for the three road cars there is only a least life
    assert b['power']['middle'] < 1  # the model promises more than most real engines give, and says so


@pytest.mark.parametrize('q', [Layout(2, 4, gap=90), Layout(1, 4, 2, kind='opposed')])
def test_the_chamber_that_burns_is_the_chamber_that_was_asked_for(q):
    v, _, found = sample(q)
    e = found['chamber']
    clear = np.pi / 4 * e['bore'][0] ** 2 * e['stroke'][0] * (2 if q.kind == 'opposed' else 1) / (e['ratio'][0] - 1)
    assert prove.chamber_of(e, 0, q).volume() == pytest.approx(clear, rel=0.03)


# ---- where everything is

@settings(max_examples=examples(40))
@given(st.sampled_from(KINDS), st.floats(0, 720))
def test_a_piston_is_at_its_top_when_its_cylinder_fires_and_no_rod_changes_its_length(q, turned):
    """In a star only the master's piston is at its top exactly then. The others, hung on its flanges, come as high a few degrees off."""
    _, _, found = sample(q)
    there = scene.scene(q, found)
    each = 2 if q.kind == 'opposed' else 1
    assert len(there['cylinders']) == q.cylinders
    for n, c in enumerate(there['cylinders']):
        hangs = c.get('master', c['dir']) != c['dir']
        assert scene.pose(there, c['fires'])[n * each]['way'] < (0.02 if each == 2 or hangs else 1e-9) * there['size']['stroke']
        assert not hangs or min(scene.pose(there, c['fires'] + x)[n]['way'] for x in np.arange(-25, 25, 0.5)) == pytest.approx(0, abs=1e-6)
    for n, p in enumerate(scene.pose(there, turned)):
        c = there['cylinders'][n // each]
        assert np.linalg.norm(np.subtract(p['big'], p['small'])) == pytest.approx(c.get('link', there['size']['rod'])) and -1e-6 <= p['way'] <= there['size']['stroke'] * (1.08 if 'link' in c else 1 + 1e-9)


@pytest.mark.skipif(not shutil.which('node'), reason='needs node')
def test_the_page_works_out_the_same_places_and_the_same_curves(tmp_path):
    """The logic of the page, run by itself, against the same sums here."""
    text = PAGE.read_text(encoding='utf-8')
    logic = text.split('<script id="logic">')[1].split('</script>')[0]
    (tmp_path / 'logic.js').write_text(logic, encoding='utf-8')
    cases = []
    for q in KINDS:
        there = scene.scene(q, sample(q)[2])
        cases += [{'there': there, 'turned': t, 'want': scene.pose(there, t)} for t in (0.0, 101.0, 500.0)]
    tune = {'rpm': [1, 2], 'spark': [-4, 0, 4], 'mixture': [0, 10], 'power': [[[s + m, 2 * s] for m in (0, 10)] for s in (1, 2, 5)]}
    (tmp_path / 'cases.json').write_text(json.dumps({'cases': cases, 'tune': tune}), encoding='utf-8')
    (tmp_path / 'run.js').write_text('''const { pose, between, tuned } = require("./logic.js"), { cases, tune } = require("./cases.json");
const worst = Math.max(...cases.flatMap((c) => pose(c.there, c.turned).flatMap((p, k) => { const w = c.want[k]; return [p.way - w.way, ...p.big.map((v, i) => v - w.big[i]), ...p.small.map((v, i) => v - w.small[i])].map(Math.abs); })));
console.log(JSON.stringify([worst, between([1, 3, 9], 1.5), between([1, 3], 7), tuned(tune, 0, 0), tuned(tune, 2, 5)]));''', encoding='utf-8')
    said = json.loads(subprocess.run([shutil.which('node'), 'run.js'], cwd=tmp_path, capture_output=True, text=True, check=True, timeout=60).stdout)
    assert said[0] < 1e-12 and said[1:3] == [6, 3] and said[3] == [2, 4] and said[4] == pytest.approx([8.5, 7.0])
