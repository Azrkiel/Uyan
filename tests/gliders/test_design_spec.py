import pytest
from pydantic import ValidationError

from uyan.gliders.design_spec import DesignSpec, preset, from_candidate

def test_revision_validation_and_independent_instances():
    spec = preset()
    altered = spec.model_dump()
    altered['parameters']['wing']['dihedral_deg'] = 15
    with pytest.raises(ValidationError):
        DesignSpec.model_validate(altered)
    altered = spec.model_dump()
    altered['parameters']['tail']['vt_panel_span'] = .15
    with pytest.raises(ValidationError):
        DesignSpec.model_validate(altered)
    one, two = spec.build(), spec.build()
    one.wing_x = .2
    one.wing.span = 1.2
    assert two.wing_x is None and two.wing.span == 1.1
    assert spec.digest() == preset().digest()
    altered = spec.model_dump()
    altered['request']['launch_height_m'] = 20
    assert DesignSpec.model_validate(altered).digest() != spec.digest()


def test_candidate_placement_is_preserved():
    spec = preset()
    p = spec.model_dump()['parameters']
    for family in p:
        p[family]['id'] = 'candidate'
    candidate = dict(parameters=p, request=spec.request.model_dump(), wing_le_x_m=.18,
                     payload_x_m=.16, ballast_kg=.005, tail_incidence_deg=-2)
    restored = from_candidate(candidate)
    assert restored.build().wing_position()[0] == .18
    assert restored.build().tail_incidence_deg == -2
    assert restored.build().payload_x == .16
