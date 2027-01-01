"""Independent planform controls, deterministic search and revision binding."""
from dataclasses import asdict
import random

import numpy as np
import pytest

from uyan.aircraft.glider.requirements import GliderMissionRequirements as Mission


def test_shape_search_cannot_claim_physical_construction():
    with pytest.raises(ValueError, match='shape'):
        Mission(launch={'method': 'drop'}, process='sheet_foam',
                construction='segmented_foam_wing_v1',
                discovery={'wing_shape': 'multi_station'})


def test_station_chords_change_real_geometry_without_moving_dihedral_joints():
    from uyan.aircraft.glider.shapes import ShapedWing, wing_from_parameters, ETAS
    from tests.aircraft.test_pipeline import example
    _, _, gl = example()
    original = gl.wing.surface()
    wing = ShapedWing(**asdict(gl.wing), chord_factors=(1., 1.15, .85, 1.1, 1.))
    surface = wing.surface()
    assert len(surface.sections) == 5
    assert [s.y for s in surface.sections] == pytest.approx(np.array(ETAS)*wing.span/2)
    assert surface.sections[1].chord == pytest.approx(gl.wing.chord_at(ETAS[1])*1.15)
    assert surface.sections[2].chord == pytest.approx(original.sections[1].chord*.85)
    assert surface.sections[2].z == 0.
    assert surface.sections[-1].z == original.sections[-1].z
    assert surface.true_area() != pytest.approx(original.true_area(), rel=1e-4)
    restored = wing_from_parameters(asdict(wing))
    assert restored.surface() == surface


@pytest.mark.parametrize('factors', [(1., 1., 1.), (1., 2., 1., 1., 1.),
                                    (1., float('nan'), 1., 1., 1.),
                                    (.9, 1., 1., 1., 1.), (True, 1., 1., 1., 1.)])
def test_unbounded_or_malformed_shape_cannot_be_reconstructed(factors):
    from uyan.aircraft.glider.shapes import ShapedWing
    from tests.aircraft.test_pipeline import example
    _, _, gl = example()
    with pytest.raises(ValueError):
        ShapedWing(**asdict(gl.wing), chord_factors=factors)


def test_shape_sampling_is_seeded_and_local_changes_preserve_bounds():
    from uyan.aircraft.glider.shapes import sample_shape
    from tests.aircraft.test_pipeline import example
    _, _, gl = example()
    a = sample_shape(gl.wing, random.Random(42))
    b = sample_shape(gl.wing, random.Random(42))
    assert asdict(a) == asdict(b)
    assert a.chord_factors != (1.,)*5
    child = sample_shape(gl.wing, random.Random(9), a, radius=.05)
    assert all(abs(x-y) <= .05 for x, y in zip(a.chord_factors, child.chord_factors))


def test_shape_search_withholds_the_old_feasibility_bound():
    from uyan.aircraft.glider.feasibility import feasibility
    from uyan.aircraft.glider.calibration import initial
    req = Mission(launch={'method': 'drop'}, reference_target=1200.,
                  discovery={'wing_shape': 'multi_station'})
    report = feasibility(req, initial())
    assert report['optimistic_bound'] is None
    assert report['bound_state'] == 'rebuild_required_for_shape'
    assert report['verdict'] == 'marginal' and report['continue_search'] is True


def test_shaped_parameters_cannot_be_used_for_a_baseline_mission():
    from uyan.aircraft.glider.shapes import sample_shape, wing_from_parameters
    from tests.aircraft.test_pipeline import example
    req, _, gl = example()
    with pytest.raises(ValueError, match='discovery mode'):
        wing_from_parameters(asdict(sample_shape(gl.wing, random.Random(1))), req)


def test_real_shaped_candidate_passes_the_existing_solver_gates():
    from uyan.aircraft.glider.shapes import ShapedWing
    from uyan.aircraft.glider.calibration import initial
    from uyan.aircraft.glider.model import configuration, evaluate_candidate
    from tests.aircraft.test_pipeline import example
    req, _, gl = example()
    data = req.model_dump(mode='json')
    data['discovery']['wing_shape'] = 'multi_station'
    req = Mission.model_validate(data)
    request, gl.cfg = configuration(req, initial(), 'sheet_foam')
    gl.wing = ShapedWing(**asdict(gl.wing), chord_factors=(1., 1.02, .99, 1.01, 1.))
    result = evaluate_candidate(gl, request, req, initial(), 'sheet_foam')
    assert result['valid'], result['fail_reasons']
    assert result['validity_envelope']['min_confidence'] >= .8
    assert result['manufacturability']['manufacturing_ready'] is False
    assert result['objective_value'] > 0


def test_shape_sections_drive_mass_and_mesh_and_survive_reconstruction(tmp_path):
    from uyan.aircraft.glider.shapes import ShapedWing, wing_from_parameters
    from uyan.aircraft.glider.geometry import export_bundle, load_part_mesh, surface_rings
    from tests.aircraft.test_pipeline import example
    _, _, gl = example()
    base_mass = gl.mass_summary()['mass']
    gl.wing = ShapedWing(**asdict(gl.wing), chord_factors=(1., 1.15, 1.15, 1.15, 1.))
    assert gl.mass_summary()['mass'] > base_mass
    surface = gl.wing_surface()
    bundle = export_bundle(gl, tmp_path, '0123456789ab')
    part = next(p for p in bundle['parts'] if p['name'] == 'wing_0')
    mesh = load_part_mesh(tmp_path/part['file'])
    for ring in surface_rings(surface):
        for vertex in ring:
            assert np.min(np.linalg.norm(mesh.vertices-vertex, axis=1)) < 2e-7
    gl.wing = wing_from_parameters(asdict(gl.wing))
    assert gl.wing_surface() == surface
