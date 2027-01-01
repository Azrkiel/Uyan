"""The three tests of aircraft as a person gives them a design: what is found, what is refused, and what is told of both."""
import copy
import json
import math
import os
import re

import pytest
from uyan import bench, cli
from uyan.benches import aircraft as benches

BUILD, LAYOUT, PUSHED = benches.BUILD, benches.LAYOUT, benches.PUSHED
NATIVE = bool(os.environ.get('UYAN_XFOIL_BIN') and os.environ.get('UYAN_AVL_BIN'))


def quiet(text):
    pass


def changed(design, **more) -> dict:
    return {**copy.deepcopy(design), **more}


def failed(report) -> list:
    return [c['name'] for c in report.checks if not c['passed']]


# ------------------------------------------------------------------ after a push

def pushed(**coefficients) -> dict:
    return changed(PUSHED, coefficients={**PUSHED['coefficients'], **coefficients})


def test_steady_flight_is_what_the_equations_say():
    report = benches.aircraft(PUSHED, None, quiet)
    c, at = PUSHED['coefficients'], report.data['steady']['flight_state']
    up = -c['Cm0'] / c['Cma']
    lift = c['CL0'] + c['CLa'] * up
    down = math.atan2(c['CD0'] + c['k'] * lift ** 2, lift)
    assert report.passed and len(report.checks) == 6
    assert at['alpha_deg'] == pytest.approx(math.degrees(up), abs=1e-6)
    assert at['speed_m_s'] == pytest.approx(math.sqrt(2 * 0.5 * 9.80665 * math.cos(down) / (1.225 * 0.3 * lift)), rel=1e-6)


def test_what_grows_is_told_and_fails():
    assert failed(benches.aircraft(pushed(Cma=0.3, Cm0=0.0), None, quiet))
    spiral = benches.aircraft(pushed(Clb=-0.005), None, quiet)
    assert 'twice as strong' in dict(spiral.facts)['Turning in (spiral)']
    strict = benches.aircraft({**pushed(Clb=-0.005), 'limits': {'spiral_min_time_to_double_s': 1e4}}, None, quiet)
    assert failed(strict) == ['Turning in (spiral)']
    swaying = benches.aircraft({**PUSHED, 'limits': {'dutch_roll_min_damping': 1.5}}, None, quiet)
    assert failed(swaying) == ['Swaying (Dutch roll)'] and 'at least 1.5' in [c['says'] for c in swaying.checks if not c['passed']][0]


def test_a_control_holds_a_speed_and_the_air_can_lag():
    held = benches.aircraft({**PUSHED, 'speed_m_s': 9.0, 'trim_with': 'elevator'}, None, quiet)
    assert held.data['steady']['flight_state']['speed_m_s'] == 9.0 and 'Holds that with its elevator' in dict(held.facts)
    late = {'CL_alphadot': 0.5, 'Cm_alphadot': -0.5, 'CY_betadot': 0, 'Cl_betadot': 0, 'Cn_betadot': 0}
    both = [benches.aircraft({**PUSHED, **more}, None, quiet) for more in ({}, {'delayed': late})]
    assert 'was not given' in both[0].note and 'was not given' not in both[1].note
    assert both[0].data['judged']['modes']['short_period']['real_per_s'] != both[1].data['judged']['modes']['short_period']['real_per_s']


@pytest.mark.parametrize('design, says', [
    (changed(PUSHED, mass_kg=0), 'mass_kg'), (changed(PUSHED, limits_deg={}), 'limits_deg: one for each control, aileron, elevator'), (pushed(CLb=1), 'CLb: not one'),
    ({**PUSHED, 'coefficients': {k: v for k, v in PUSHED['coefficients'].items() if k != 'Cmq'}}, 'coefficients.Cmq: Field required'), (pushed(CLa='much'), 'coefficients.CLa'), (pushed(alpha_range_deg=[5, 5]), 'nothing to look at'),
    (changed(PUSHED, inertia_kg_m2={'Ixx': 1, 'Iyy': 1, 'Izz': 9}), 'inertia_kg_m2'), (changed(PUSHED, speed_m_s=9), 'trim_with'), (changed(PUSHED, speed_m_s=900, trim_with='elevator'), 'speed_m_s: from')])
def test_what_is_no_aircraft_is_refused_in_words(design, says):
    with pytest.raises(bench.DesignError, match=says):
        benches.aircraft(design, None, quiet)


def test_the_boeing_747_moves_as_published():
    lines = list(benches.boeing_747(quiet))[1:]
    assert len(lines) == 5
    for line in lines:
        numbers = [float(x) for x in re.findall(r'[+-]?\d+\.\d+', line)]
        half = len(numbers) // 2
        assert numbers[:half] == pytest.approx(numbers[half:], abs=1.1e-4), line


# ------------------------------------------------------------------ a layout

def test_a_swept_wing_balances_without_a_tail():
    report = benches.layout(LAYOUT, None, quiet)
    assert report.passed, failed(report)
    assert report.data['balance']['mesh_levels'][-1]['speed_m_s'] > 3 and len(report.data['controls']['mesh_levels'][0]['channels']) == 2
    rolls = dict(report.facts)['Elevon roll']
    assert 'mNm of roll' in rolls and 'pitch' in dict(report.facts)['Elevon pitch']


def test_a_layout_that_does_not_balance_says_why():
    report = benches.layout({'family': 'canard', 'parameters': {}, 'aircraft_revision': 'x', 'builder_revision': 'y'}, None, quiet)
    assert failed(report) == ['It balances by itself with its controls in the middle'] and 'no angle' in report.checks[0]['says'] and report.data['controls'] is None


@pytest.mark.parametrize('design, says', [({'kind': 'layout', 'family': 'box'}, 'family'), (changed(LAYOUT, parameters={'wing': {'span_m': 9}}), 'parameters.wing.span_m'), (changed(LAYOUT, parameters={'wing': {'sweep_deg': 2.0}}), 'sweep'), (changed(LAYOUT, altitude_m=-1), 'altitude_m')])
def test_what_is_no_layout_is_refused_in_words(design, says):
    with pytest.raises(bench.DesignError, match=says):
        benches.layout(design, None, quiet)


# ------------------------------------------------------------------ built

@pytest.fixture(scope='module')
def built(tmp_path_factory):
    folder = tmp_path_factory.mktemp('built')
    return benches.build(BUILD, folder, quiet), folder


def test_a_glider_of_foam_and_rods_is_built_measured_and_flown(built):
    report, folder = built
    assert report.passed, [c for c in report.checks if not c['passed']]
    assert len(report.checks) == 5 and report.data['report']['status'] == 'screened'
    bands = report.data['report']['uncertainty']['bands']['distance_m']
    assert 50 < bands['p10'] < bands['p50'] < bands['p90'] < 300
    assert len(list((folder / 'parts').glob('*.stl'))) == len(report.data['report']['closure']['parts'])


def test_what_it_saves_and_what_mirum_saves_are_known_again(built, tmp_path):
    report, folder = built
    assert bench.opened(folder)[0].key == 'glider-build'
    saved = json.loads((folder / 'parts/design.json').read_text(encoding='utf-8'))
    (tmp_path / 'design.json').write_text(json.dumps(saved), encoding='utf-8')
    found, design = bench.opened(tmp_path)
    assert found.key == 'glider-build' and 'elite' in design
    again = benches.build(design, None, quiet)
    assert again.passed and again.data['report']['uncertainty'] == report.data['report']['uncertainty']
    assert again.data['report']['design_revision_sha256'] == report.data['report']['design_revision_sha256']


def test_one_straight_rod_under_raised_wings_is_refused():
    plain = changed(BUILD, requirements={**BUILD['requirements'], 'construction': 'screening_oml', 'minimum_performance': 5000.0})
    report = benches.build(plain, None, quiet)
    # built this way it weighs something else than the glider that the file was trimmed for, so it also flies differently
    assert failed(report) == ['It flies with the weight and balance of its parts', 'Its spar lies inside the wing', 'Distance reaches what was asked']


def test_a_glider_that_breaks_a_limit_is_not_built(tmp_path):
    design = copy.deepcopy(BUILD)
    design['parameters']['tail']['h_span'] = 0.16
    report = benches.build(design, tmp_path, quiet)
    assert failed(report) == ['It flies and can be built'] and 'tail volume' in report.checks[0]['says'] and not (tmp_path / 'parts').exists()


def test_a_failure_that_no_check_knows_is_still_told():
    told = benches._closed({'closure': {'failures': ['something new']}})
    assert told == [{'name': 'Something new', 'passed': False, 'says': ''}]


@pytest.mark.parametrize('design, says', [(changed(BUILD, requirements={}), 'requirements.launch'), (changed(BUILD, requirements={'launch': {'method': 'drop'}}), 'say how it is built'), (changed(BUILD, parameters={'wing': {}}), 'Not a glider'), (changed(BUILD, wheels=3), 'wheels'),
                                          ({'elite': {}, 'requirements': {'launch': {'method': 'drop'}}}, 'Not a glider')])
def test_what_is_no_glider_is_refused_in_words(design, says):
    with pytest.raises(bench.DesignError, match=says):
        benches.build(design, None, quiet)


def test_a_second_opinion_needs_both_programs(monkeypatch):
    for name in ('UYAN_XFOIL_BIN', 'UYAN_AVL_BIN'):
        monkeypatch.setenv(name, '/no/such/program')
    assert 'XFOIL and AVL' in next(benches.reference_gliders(quiet))
    plain = changed(BUILD, requirements={**BUILD['requirements'], 'construction': 'screening_oml'})
    with pytest.raises(bench.DesignError, match='needs XFOIL'):
        benches.build(plain, None, quiet, second_opinion=True)


@pytest.mark.skipif(not NATIVE, reason='needs XFOIL and AVL')
def test_xfoil_and_avl_give_a_second_opinion(tmp_path):
    plain = changed(BUILD, requirements={**BUILD['requirements'], 'construction': 'screening_oml'})
    report = benches.build(plain, tmp_path, quiet, second_opinion=True)
    other = report.data['second_opinion']
    assert 'XFOIL and AVL find that it flies and rights itself' in [c['name'] for c in report.checks]
    if other['state'] == 'passed':
        assert other['performance']['objective_value'] == pytest.approx(other['first'], rel=0.35)
    assert list((tmp_path / 'second-opinion').rglob('*.in'))


@pytest.mark.skipif(not NATIVE, reason='needs XFOIL and AVL')
def test_the_reference_gliders_pass_and_their_tail_heavy_twins_do_not():
    lines = list(benches.reference_gliders(quiet))
    assert len(lines) == 3 and all('tail-heavy is refused' in line for line in lines), lines


def test_from_the_command(tmp_path, capsys):
    for n, design in enumerate((PUSHED, LAYOUT)):
        path = tmp_path / f'{n}.json'
        path.write_text(json.dumps(design), encoding='utf-8')
        assert cli.main(['test', str(path), '--no-files', '--json']) == 0
        assert json.loads(capsys.readouterr().out)[0]['test'] == design['kind']
