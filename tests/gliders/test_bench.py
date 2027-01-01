"""A glider as a person gives it: what is found, what is refused, and that no reason against one gets lost."""
import copy
import json
import re
from pathlib import Path

import pytest
from uyan import bench, cli
from uyan.benches import gliders
from uyan.gliders.design_spec import DesignSpec, preset
from uyan.gliders.model import analysis

EXAMPLE = gliders.EXAMPLE


def quiet(text):
    pass


def changed(part, **more) -> dict:
    design = copy.deepcopy(EXAMPLE)
    design['parameters'][part].update(more)
    return design


def failed(report) -> list:
    return [c['name'] for c in report.checks if not c['passed']]


@pytest.fixture(scope='module')
def plain():
    return gliders.glider(EXAMPLE, None, quiet)


def test_the_example_is_mirums_own_and_glides_as_its_document_says(plain):
    assert gliders.known(EXAMPLE) == preset()
    assert plain.passed and len(plain.checks) == 14
    assert plain.data['glide_distance_m'] == pytest.approx(115.4, abs=0.05)
    assert plain.data['glide_distance_m'] == pytest.approx(10 * plain.data['L_over_D'])


def test_designs_as_mirum_saves_them_are_the_same_glider():
    spec = preset()
    found = {'id': 'W01-F01-T01', 'rank': 1, 'parameters': {k: {'id': 'X', **v} for k, v in spec.model_dump()['parameters'].items()}, 'request': spec.request.model_dump(), 'wing_le_x_m': 0.18, 'payload_x_m': 0.16, 'ballast_kg': 0.005, 'tail_incidence_deg': -2.0}
    report = {'implementation': 'glider-explorer-2', 'design': spec.model_dump(), 'metrics': {}}
    assert gliders.knows(found) and gliders.knows(report) and gliders.knows(EXAMPLE) and not gliders.knows({'parameters': {}})
    assert gliders.known(found).build().wing_position()[0] == 0.18 and gliders.known(report) == spec


def test_a_change_is_seen(plain):
    small = gliders.glider(changed('tail', h_span=0.15, h_root_chord=0.04), None, quiet)
    assert 'Its tail has the right size' in failed(small) and 'L_over_D' not in small.data and 'was not worked out' in small.note
    flat = gliders.glider(changed('wing', dihedral_deg=3), None, quiet)
    assert flat.data['Clb'] > plain.data['Clb']
    high = copy.deepcopy(EXAMPLE)
    high['request']['launch_height_m'] = 20
    assert gliders.glider(high, None, quiet).data['glide_distance_m'] == pytest.approx(2 * plain.data['glide_distance_m'])


def test_the_forces_at_one_speed_and_angle():
    at = {**EXAMPLE, 'flight_conditions': {'mode': 'specified', 'airspeed_m_s': 7, 'alpha_deg': 6, 'beta_deg': 3, 'altitude_m': 1500}}
    report = gliders.glider(at, None, quiet)
    assert report.passed and report.data['lift_N'] > 0 and 'cannot' not in report.note and 'glide_distance_m' not in report.data
    fast = gliders.glider({**at, 'flight_conditions': {**at['flight_conditions'], 'airspeed_m_s': 12}}, None, quiet)
    assert failed(fast) == ['Specified airspeed exceeds designer maximum']


@pytest.mark.parametrize('design, says', [(changed('wing', span=9), 'wing.span'), (changed('wing', naca='9999'), 'aerofoil|airfoil'), (changed('tail', kind='V'), 'tail'), ({'kind': 'glider'}, 'parameters: Field required'), ({**EXAMPLE, 'engine': 1}, 'engine')])
def test_what_is_no_glider_is_refused_in_words(design, says):
    with pytest.raises(bench.DesignError, match=says):
        gliders.glider(design, None, quiet)


def test_every_reason_against_a_glider_has_its_check(plain):
    spec = DesignSpec.model_validate({k: v for k, v in EXAMPLE.items() if k != 'kind'})
    source = Path(analysis.__file__).read_text(encoding='utf-8')
    reasons = re.findall(r'fails\.append\("([^"]+)"', source)
    assert len(reasons) > 25
    found = {**plain.data, 'spiral_time_to_double_s': 9.0}
    for reason in reasons:
        told = gliders.checks({**found, 'fail_reasons': reason}, spec, spec.build().cfg['limits'])
        assert len(told) == 14 and [reason in c['says'] for c in told if not c['passed']] == [True], reason
    assert gliders.checks({**found, 'fail_reasons': 'something new'}, spec, spec.build().cfg['limits'])[-1] == {'name': 'Something new', 'passed': False, 'says': ''}


def test_from_the_command_and_back_again(tmp_path, capsys):
    (tmp_path / 'my.json').write_text(json.dumps(EXAMPLE), encoding='utf-8')
    assert cli.main(['test', str(tmp_path / 'my.json'), '--out', str(tmp_path / 'a')]) == 0
    folder = next((tmp_path / 'a').iterdir())
    assert 'From 10 m up' in capsys.readouterr().out and bench.opened(folder)[0].key == 'glider'
    assert cli.main(['test', str(folder), '--no-files', '--json']) == 0
    assert json.loads(capsys.readouterr().out)[0]['test'] == 'glider'
