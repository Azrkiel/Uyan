"""A cantilever, a plate under pressure and a bar that conducts heat, from their numbers."""
from __future__ import annotations

from ..bench import Bench, DesignError, Report

BEAM = {'family': 'rectangular_cantilever', 'units': 'mm_N_MPa', 'length_mm': 200.0, 'width_mm': 20.0, 'height_mm': 10.0, 'dimensional_tolerance_mm': 0.05, 'youngs_modulus_mpa': 69000.0, 'allowable_stress_mpa': 180.0, 'tip_force_n': 50.0, 'max_tip_deflection_mm': 2.0,
        'material_reference': '6061-T6, a round figure to start from', 'assumptions': 'ideal_clamp_end_force_linear_elastic'}
PLATE = {'family': 'rectangular_plate', 'units': 'mm_N_MPa', 'length_a_mm': 600.0, 'width_b_mm': 400.0, 'thickness_mm': 6.0, 'edge_condition': 'clamped', 'pressure_mpa': 0.01, 'youngs_modulus_mpa': 69000.0, 'poissons_ratio': 0.33, 'allowable_stress_mpa': 120.0, 'max_deflection_mm': 1.0,
         'dimensional_tolerance_mm': 0.05, 'material_reference': {'source_kind': 'illustrative', 'reference': '6061-T6, a round figure to start from'}, 'assumptions': 'kirchhoff_uniform_pressure_uniform_edges_linear_elastic'}
BAR = {'length_mm': 100.0, 'width_mm': 10.0, 'depth_mm': 10.0, 'conductivity_w_m_k': 167.0, 'power_w': 5.0, 'sink_k': 293.15, 'sink_region': 'bar.cold_end', 'heat_region': 'bar.hot_end', 'insulation_region': 'bar.sides', 'material_reference': '6061-T6, a round figure to start from', 'alpha_per_k': 2.36e-5,
       'reference_k': 293.15, 'restraint': 'cold_fixed_hot_free', 'uniform_delta_k': 1.0, 'field_reference': 'conduction.temperature', 'transfer_model': 'common_x_linear_trapezoid_v1', 'cold_gap_mm': 0.1, 'clearance_allowance_mm': 0.02}


def _known(model, design):
    from pydantic import ValidationError
    try:
        return model.model_validate(design)
    except ValidationError as exc:
        what = exc.errors()[0]
        where = '.'.join(str(x) for x in what['loc'])
        raise DesignError(f'{where + ": " if where else ""}{what["msg"]}') from None


def beam(design: dict, folder, say, **_) -> Report:
    from ..beams import structural
    from ..beams.beam_spec import CantileverSpec
    spec = _known(CantileverSpec, design)
    case = structural.Case(span_m=spec.length_mm / 1000, width_m=spec.width_mm / 1000, depth_m=spec.height_mm / 1000, youngs_modulus_pa=spec.youngs_modulus_mpa * 1e6, force_n=spec.tip_force_n, load_region=spec.load_region or structural.TIP,
                           support_region=spec.support_region or structural.ROOT, units='SI')
    found = structural.analyze(structural.prepare(case))
    last = found['samples'][-1]
    bends, stress = last['tip_displacement_mm'], last['root_bending_stress_mpa']
    off, change, pull = found['displacement_relative_errors'][-1], found['finest_pair_relative_change'], max(found['reaction_relative_errors'])
    checks = [{'name': 'Bends no more than allowed at its end', 'passed': bends <= spec.max_tip_deflection_mm, 'says': f'{bends:.4g} mm, limit {spec.max_tip_deflection_mm:g}'},
              {'name': 'Stress at the clamp is allowed', 'passed': stress <= spec.allowable_stress_mpa, 'says': f'{stress:.4g} MPa, limit {spec.allowable_stress_mpa:g}'},
              {'name': 'Finite elements agree with the formula', 'passed': off <= structural.TIP_ERROR_LIMIT, 'says': f'{off:.2g} off'},
              {'name': 'A finer mesh says the same', 'passed': change < structural.MESH_CHANGE_LIMIT, 'says': f'{change:.2g} between the two finest'},
              {'name': 'The clamp carries the whole load', 'passed': pull <= structural.REACTION_ERROR_LIMIT, 'says': f'{pull:.2g} off'}]
    return Report('Beam clamped at one end, pushed at the other', [('Size', f'{spec.length_mm:g} x {spec.width_mm:g} x {spec.height_mm:g} mm'), ('Its end moves', f'{bends:.4g} mm'), ('Stress at the clamp', f'{stress:.4g} MPa'), ('Turning moment at the clamp', f'{abs(last["root_reaction_moment_n_mm"]) / 1000:.4g} Nm')], checks,
                  'A slender straight beam with an ideal clamp, bent a little: no shear, no buckling, no fatigue, no stress where a real clamp grips.', data={'samples': found['samples']})


def plate(design: dict, folder, say, **_) -> Report:
    from ..beams.plate_spec import PlateSpec, evaluate_static_guards
    from ..beams.plate_verify import _gate, _new_report, _plain, _run_physics_gates
    spec = _known(PlateSpec, design)
    report = _new_report(spec)
    for r in evaluate_static_guards(spec):
        _gate(report, 'guards', r['guard'], r['quantity'], r['limit'], 'ge' if r['guard'] == 'thin_ratio' else 'within', r['passed'], f'Static guard {r["guard"]} failed')
        if report['rejection'] is not None:
            break
    if report['rejection'] is None:
        _run_physics_gates(report, spec)
    report = _plain(report)
    words = {'thin_ratio': 'Thin enough for this kind of sum', 'aspect_ratio': 'Not too long for its width', 'material': 'A material that the sums hold for', 'small_deflection': 'Bends little beside its own thickness', 'equilibrium': 'The edges carry the whole load', 'mesh_convergence_deflection': 'A finer mesh bends the same',
             'mesh_convergence_stress': 'A finer mesh has the same stress', 'symmetry': 'One quarter stands for the whole', 'benchmark_deflection': 'Bends as the independent solution says', 'benchmark_stress': 'Stress as the independent solution says', 'deflection_limit': 'Bends no more than allowed', 'stress_limit': 'Stress is allowed'}
    checks = []
    for key, name in words.items():
        c = report['guards'].get(key) or report['checks'].get(key)
        says = c['reason'] or '' if c['quantity'] is None else f'{c["quantity"]:.4g}, limit {c["limit"] if not isinstance(c["limit"], list) else " to ".join(f"{x:g}" for x in c["limit"])}'
        checks.append({'name': name, 'passed': c['state'] == 'passed', 'says': says if c['state'] != 'not_evaluated' else 'not asked, because an earlier check failed'})
    last = (report['mesh_history'] or [None])[-1]
    facts = [('Size', f'{spec.length_a_mm:g} x {spec.width_b_mm:g} x {spec.thickness_mm:g} mm'), ('Edges', spec.edge_condition.replace('_', ' ')), ('Pressure', f'{spec.pressure_mpa * 1000:g} kPa')]
    if last:
        facts += [('Its middle moves', f'{last["w_max"]:.4g} mm'), ('Greatest stress (von Mises)', f'{last["vm_max_mpa"]:.4g} MPa')]
    return Report('Plate under even pressure', facts, checks, ' '.join(f'{line}.' for line in report['limitations']), data=report)


def bar(design: dict, folder, say, **_) -> Report:
    from ..beams import thermal
    from ..beams.bar_spec import ThermalBarSpec, si_case
    try:
        spec = _known(ThermalBarSpec, design)
        found = thermal.run(si_case(spec.model_dump()))
    except thermal.Diagnostic as exc:
        raise DesignError(str(exc)) from None
    stages = found['stages']
    checks, facts = [], [('Size', f'{spec.length_mm:g} x {spec.width_mm:g} x {spec.depth_mm:g} mm'), ('Heat put in at its end', f'{spec.power_w:g} W')]
    names = {'conduction': 'The temperature agrees with the formula, and no heat is lost', 'expansion': 'It grows as the formula says', 'clearance': 'It does not close its gap'}
    for key, name in names.items():
        result = stages[key].get('result')
        checks.append({'name': name, 'passed': bool(result) and result['state'] == 'passed', 'says': '' if result else 'not asked, because an earlier check failed'})
    if 'result' in stages['conduction']:
        facts.append(('Hot end', f'{stages["conduction"]["result"]["samples"][-1]["hot_k"] - 273.15:.2f} C'))
    if 'result' in stages['clearance']:
        r = stages['clearance']['result']
        facts += [('It grows by', f'{r["expansion_m"] * 1e6:.2f} thousandths of a mm'), ('Gap left', f'{r["gap_m"] * 1e3:.4f} mm')]
        checks[-1]['says'] = f'{r["margin_m"] * 1e3:.4f} mm more than the {spec.clearance_allowance_mm:g} mm asked for'
    return Report('Bar that is heated at one end', facts, checks, 'Steady heat along a straight bar whose sides let none out. No contact resistance, no radiation, one conductivity at every temperature.', data=found)


BENCHES = [
    Bench('beam', 'Beam', 'How far a cantilever bends under a force at its end, and its stress at the clamp, by finite elements beside the formula.', beam, lambda d: isinstance(d, dict) and d.get('family') == 'rectangular_cantilever', example=BEAM),
    Bench('plate', 'Plate', 'How far a flat plate bends under pressure, clamped or resting on its edges, and its greatest stress, by finite elements beside an independent solution.', plate, lambda d: isinstance(d, dict) and d.get('family') == 'rectangular_plate', example=PLATE),
    Bench('hot-bar', 'Hot bar', 'How hot a bar gets that is heated at one end, how much it grows, and whether its gap closes.', bar, lambda d: isinstance(d, dict) and {'heat_region', 'sink_region'} <= set(d), example=BAR),
]
