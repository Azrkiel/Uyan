"""Beam, plate and bar as a person gives them."""
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from uyan import bench
from uyan.beams import structural, thermal
from uyan.benches import beams

QUIET = (None, lambda text: None)


@settings(max_examples=60, deadline=None)
@given(span=st.floats(0.2, 3), slim=st.floats(10.5, 60), flat=st.floats(10.5, 60), force=st.floats(0.5, 500))
def test_a_beam_bends_with_the_cube_of_its_length_and_its_clamp_carries_all(span, slim, flat, force):
    found = [structural.analyze(structural.prepare(structural.Case(k * span, span / flat, span / slim, 70e9, force, structural.TIP, structural.ROOT, 'SI'))) for k in (1.0, 2.0)]
    ends = [f['samples'][-1] for f in found]
    assert ends[1]['tip_displacement_mm'] == pytest.approx(8 * ends[0]['tip_displacement_mm'], rel=1e-7)
    assert all(f['state'] == 'passed' and e['root_reaction_force_n'] == pytest.approx(-force, rel=1e-6) for f, e in zip(found, ends))


@settings(max_examples=60, deadline=None)
@given(long=st.floats(0.01, 0.9), watts=st.floats(0.01, 90), more=st.floats(1.1, 4))
def test_a_bar_gets_hotter_with_its_length_and_its_heat(long, watts, more):
    rise = lambda l, w: thermal.solve_conduction(c := thermal.Case(l, 0.02, 0.02, 200.0, w, 300.0, 'bar.cold_end', 'bar.hot_end', 'bar.sides', 2e-5, 300.0, thermal.FREE, 0.005, 0.0, thermal.FIELD_REF), thermal.conduction_inputs(c))['samples'][-1]['rise_k']  # noqa: E731
    assert rise(long, watts) == pytest.approx(watts * long / (200.0 * 0.02 * 0.02), rel=1e-6)
    assert rise(long, watts * more if watts * more <= 100 else watts) >= rise(long, watts)


@pytest.mark.parametrize('key, change, fails', [('beam', {'tip_force_n': 200.0}, 'Bends no more than allowed at its end'), ('beam', {'allowable_stress_mpa': 20.0}, 'Stress at the clamp is allowed'), ('plate', {'max_deflection_mm': 0.3}, 'Bends no more than allowed'),
                                                ('plate', {'thickness_mm': 30.0}, 'Thin enough for this kind of sum'), ('hot-bar', {'cold_gap_mm': 0.03}, 'It does not close its gap')])
def test_what_breaks_a_limit_is_told(key, change, fails):
    b = bench.called(key)
    assert b.run(b.example, *QUIET).passed
    report = b.run({**b.example, **change}, *QUIET)
    assert not report.passed and fails in [c['name'] for c in report.checks if not c['passed']]


@pytest.mark.parametrize('key, change', [('beam', {'length_mm': -1.0}), ('beam', {'colour': 'red'}), ('plate', {'edge_condition': 'glued'}), ('hot-bar', {'heat_region': 'bar.ends'}), ('hot-bar', {'power_w': 1e9})])
def test_a_design_outside_of_what_the_sums_hold_for_is_refused(key, change):
    b = bench.called(key)
    with pytest.raises(bench.DesignError):
        b.run({**b.example, **change}, *QUIET)


def test_the_scorecard_survives_a_bar_in_a_text():
    report = bench.Report('T', [('a|b', 'c')], [{'name': 'n', 'passed': False, 'says': 'x|y'}])
    assert 'a\\|b' in report.scorecard() and '**no**' in report.scorecard() and beams.BENCHES
