import copy

import pytest
from pydantic import ValidationError

from uyan.gliders.spec import GliderRequest
from uyan.gliders.design_spec import preset
from uyan.gliders.limits import admissible


@pytest.mark.parametrize('changes', [
    {'launch_height_m': float('nan')}, {'evaluations': 10000}, {'objective': 'speed'},
    {'static_margin_target': 0.02, 'static_margin_min': 0.10},
    {'ranges': {'wing': {'span_m': [1.2, 0.8]}}},
    {'ranges': {'wing': {'style': []}}}, {'ranges': {'wing': {'style': ['jet']}}},
    {'ranges': {'tail': {'v_taper': [0.2, 1.5]}}},
    {'ranges': {'wing': {'span_m': [1.2, 1.3]}}, 'max_wingspan_m': 1.0},
    {'ranges': {'wing': {'span_m': [False, 1]}}},
])
def test_invalid_search_space_rejected(changes):
    with pytest.raises(ValidationError):
        GliderRequest(**changes)


def test_balancing_respects_locked_wing_mount():
    from uyan.gliders.model.analysis import balance_with_wing_slide
    gl = preset(GliderRequest(ranges={'fuselage': {'wing_station_in_pod': [0.5, 0.5]}})).build()
    expected = gl.wing_position()[0]
    balance_with_wing_slide(gl, 7, 0.12)
    assert gl.wing_x == pytest.approx(expected)


def test_nonfinite_evidence_never_qualifies():
    from tests.gliders.test_model import good_glider
    from uyan.gliders.model.config import CONFIG
    gl = good_glider(copy.deepcopy(CONFIG))
    result = admissible(gl, GliderRequest(), {'valid': True, 'L_over_D': float('nan')})
    assert not result['valid']
    assert 'nonfinite' in result['fail_reasons']
