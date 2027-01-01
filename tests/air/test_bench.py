"""A body, an aerofoil and a wing as a person gives them: what is found, what is refused, and what it agrees with."""
import json
import math
import os
from pathlib import Path

import numpy as np
import pytest
from uyan import bench, cli
from uyan.air import airfoil, law, panels, structures
from uyan.benches import air

HERE = Path(__file__).resolve().parent
XFOIL, AVL = str(HERE / 'mock_xfoil.py'), str(HERE / 'mock_avl.py')


def quiet(text):
    pass


def facts(report):
    return dict(report.facts)


def test_a_body_is_what_the_panels_say_and_its_drag_is_the_sum_of_its_parts():
    report = air.body(air.BODY, None, quiet)
    shape = law.Body([law.Station(**s) for s in air.BODY['stations']])
    alone, d = panels.air(shape, speed=20.0), report.data
    assert d['drag_area_mm2'] == alone.drag_area and d['drag_n'] == pytest.approx(0.6 * 400 * alone.drag_area * 1e-6)
    assert d['friction_mm2'] + d['form_mm2'] + d['base_mm2'] + d['vortex_mm2'] == pytest.approx(d['drag_area_mm2'])
    assert report.passed and not air.body({**air.BODY, 'most_drag_n': 0.05}, None, quiet).passed
    assert not air.body({**air.BODY, 'least_downforce_n': 50}, None, quiet).passed


@pytest.mark.parametrize('change, says', [({'stations': air.BODY['stations'][:1]}, 'two sections'), ({'speed_ms': 0}, 'speed_ms'), ({'wheels': 4}, 'wheels'), ({'stations': [{'x': 0}]}, r'stations\.0\.width'), ({'speed_ms': float('nan')}, 'speed_ms')])
def test_a_body_that_cannot_be_is_refused(change, says):
    with pytest.raises(bench.DesignError, match=says):
        air.body({**air.BODY, **change}, None, quiet)


def test_an_aerofoil_is_run_by_code_and_by_its_outline():
    report = air.airfoil({**air.FOIL, 'naca': '0012', 'from_deg': 0, 'to_deg': 20, 'step_deg': 1}, None, quiet, xfoil=XFOIL)
    assert report.passed and facts(report)['Lets go at'] == '15 degrees' and len(report.lines) == 22
    assert float(facts(report)['Lift for each radian, for a wing']) == pytest.approx(2 * math.pi, rel=0.1)
    assert not air.airfoil({**air.FOIL, 'least_lift_over_drag': 1e4}, None, quiet, xfoil=XFOIL).passed
    for design, says in (({**air.FOIL, 'points': [[0, 0]]}, 'Give either'), ({**air.FOIL, 'naca': None, 'points': [[0, 0]] * 3}, 'at least 20'), ({**air.FOIL, 'naca': None, 'points': [[k, 0] for k in range(30)]}, 'no thickness'), ({**air.FOIL, 'to_deg': -9}, 'above from_deg'), ({**air.FOIL, 'naca': '24x2'}, 'naca')):
        with pytest.raises(bench.DesignError, match=says):
            air.airfoil(design, None, quiet, xfoil=XFOIL)


def section(code: str, many: int = 80) -> list:
    """The outline of a NACA section, a metre long, from its file."""
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as where:
        airfoil.naca4_to_dat(code, f'{where}/a.dat', n_points=many)
        return [[1000 * float(v) for v in line.split()] for line in Path(where, 'a.dat').read_text(encoding='utf-8').splitlines()[1:]]


def test_an_outline_may_go_round_either_way_and_start_anywhere_on_paper():
    there = section('6409')  # so curved that much of its underside lies above its chord
    made = air.outline(there)
    assert made[0][0] == pytest.approx(1, abs=1e-3) and min(made)[0] == 0 and made[len(made) // 4][1] > made[-len(made) // 4][1]
    assert np.allclose(made, air.outline([[x + 70, y - 9] for x, y in reversed(there)]), atol=1e-9)
    with pytest.raises(bench.DesignError, match='trailing edge'):
        air.outline(there[40:] + there[:40])


@pytest.mark.skipif(not os.environ.get('UYAN_XFOIL_BIN'), reason='needs XFOIL')
def test_the_real_xfoil_finds_the_same_by_code_and_by_outline():
    asked = {**air.FOIL, 'from_deg': -2, 'to_deg': 8, 'step_deg': 1}
    a, b = (air.airfoil({**asked, **shape}, None, quiet).data for shape in ({}, {'naca': None, 'points': section('2412')}))
    assert a['alpha'] == b['alpha'] and b['Cl'] == pytest.approx(a['Cl'], abs=0.02) and b['Cd'] == pytest.approx(a['Cd'], rel=0.05)


def test_without_the_programs_it_says_what_is_missing(monkeypatch):
    for name in ('UYAN_XFOIL_BIN', 'UYAN_AVL_BIN'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('PATH', '')
    with pytest.raises(bench.DesignError, match='needs XFOIL'):
        air.airfoil(air.FOIL, None, quiet)
    assert 'AVL, for comparison' not in facts(air.wing(air.WING, None, quiet))
    with pytest.raises(bench.DesignError, match='no AVL at'):
        air.wing(air.WING, None, quiet, avl='/no/such/avl')


def elliptic(ribs=40):
    """Half an elliptic wing of 8 m span, whose lift the theory knows exactly."""
    y = 4 * np.sin(np.linspace(0, np.pi / 2, ribs))[:-1]
    chords = [*(float(math.sqrt(1 - (a / 4) ** 2)) for a in y), 1e-3]
    return [{'y_m': float(a), 'x_m': 0.25 * (1 - c), 'chord_m': c} for a, c in zip([*y, 4.0], chords)]  # its quarter line is straight, as the lifting line takes it


def test_keeps_the_shape_of_a_wing_with_many_ribs():
    ribs = [air.Rib(**r) for r in elliptic()]
    few = air._few(ribs)
    area = [np.trapezoid([r.chord_m for r in some], [r.y_m for r in some]) for some in (few, ribs)]
    assert len(few) == 12 and few[0] is ribs[0] and few[-1] is ribs[-1] and area[0] == pytest.approx(area[1], rel=0.006)


def test_an_elliptic_wing_lifts_as_the_theory_says():
    report = air.wing({**air.WING, 'ribs': elliptic(), 'lift_per_rad': 2 * math.pi, 'zero_lift_deg': 0.0, 'mass_kg': 300.0}, None, quiet)
    area = 2 * math.pi / 4 * 4 * 1
    found = report.data['lifting_line']
    assert found['lift_per_rad'] == pytest.approx(2 * math.pi / (1 + 2 / (64 / area)), rel=0.01)
    assert found['span_efficiency_e'] == pytest.approx(1.0, abs=0.01)
    if os.environ.get('UYAN_AVL_BIN'):
        assert report.data['avl']['CL_3D'] == pytest.approx(found['CL_3D'], rel=0.05) and report.data['avl']['span_efficiency_e'] == pytest.approx(1.0, abs=0.03)


def test_a_tapered_wing_is_the_same_on_both_sides_and_carries_its_weight():
    report = air.wing(air.WING, None, quiet)
    line, loads = report.data['lifting_line'], report.data['loads']
    spread = np.array(line['L_distribution'])
    assert report.passed and spread == pytest.approx(spread[::-1], rel=1e-9) and spread.argmax() == len(spread) // 2
    y = -air.WING['ribs'][-1]['y_m'] * np.cos(np.pi * np.arange(0, len(spread) + 2) / (len(spread) + 1))
    assert np.trapezoid(np.r_[0, spread, 0], y) == pytest.approx(1200 * structures.G0, rel=0.01)
    assert line['CL_3D'] == pytest.approx(loads['cl_cruise'])


def test_a_thin_spar_a_slow_flight_and_another_engine():
    thin = air.wing({**air.WING, 'spar': {**air.WING['spar'], 'cap_area_m2': 6e-4}}, None, quiet)
    assert [c['name'] for c in thin.checks if not c['passed']] == ['The spar stands the greatest pull up']
    slow = air.wing({**air.WING, 'speed_ms': 20.0}, None, quiet)
    assert not slow.checks[0]['passed']
    assert '0.451' in facts(air.wing(air.WING, None, quiet, avl=AVL))['AVL, for comparison']


@pytest.mark.skipif(not os.environ.get('UYAN_AVL_BIN'), reason='needs AVL')
def test_the_real_avl_and_the_lifting_line_agree_on_a_straight_wing():
    ribs = [{**r, 'x_m': 0.25 * (1.7881 - r['chord_m'])} for r in air.WING['ribs']]  # its quarter line is straight, as the lifting line takes it
    data = air.wing({**air.WING, 'ribs': ribs, 'speed_ms': 40.0}, None, quiet).data
    assert data['avl']['CL_3D'] == pytest.approx(data['lifting_line']['CL_3D'], rel=0.05)
    assert data['avl']['CDi'] == pytest.approx(data['lifting_line']['CDi'], rel=0.12)


@pytest.mark.parametrize('change, says', [({'ribs': air.WING['ribs'][::-1]}, 'from the middle'), ({'ribs': air.WING['ribs'][:1]}, 'ribs'), ({'spar': {**air.WING['spar'], 'material': 'cheese'}}, 'CHEESE'), ({'mass_kg': -1}, 'mass_kg'), ({'category': 'rocket'}, 'category')])
def test_a_wing_that_cannot_be_is_refused(change, says):
    with pytest.raises(bench.DesignError, match=says):
        air.wing({**air.WING, **change}, None, quiet)


def test_from_the_command_with_a_file_of_numbers(tmp_path, capsys):
    (tmp_path / 'wing.json').write_text(json.dumps(air.WING), encoding='utf-8')
    assert cli.main(['test', str(tmp_path / 'wing.json'), '--avl', AVL, '--out', str(tmp_path / 'out')]) == 0
    kept = json.loads(next((tmp_path / 'out').rglob('report.json')).read_text(encoding='utf-8'))
    assert kept['data']['avl']['CL_3D'] == pytest.approx(0.451, abs=1e-3) and 'AVL, for comparison' in capsys.readouterr().out
