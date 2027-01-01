"""Small aircraft in depth: a glider as it would be built, a layout without a tail, and how an aircraft moves after a push."""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..bench import Bench, DesignError, Report

Plus = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Any = Annotated[float, Field(allow_inf_nan=False)]
Triple = tuple[Any, Any, Any]


class _Plain(BaseModel):
    model_config = ConfigDict(extra='forbid')


def _known(model, design, where=''):
    try:
        return model.model_validate_json(json.dumps(design)) if model.model_config.get('strict') else model.model_validate(design)
    except ValidationError as exc:
        what = exc.errors()[0]
        at = '.'.join(filter(None, (where, *(str(x) for x in what['loc']))))
        raise DesignError(f'{at + ": " if at else ""}{what["msg"]}') from None


def _is(kind: str):
    return lambda design: isinstance(design, dict) and design.get('kind') == kind


# ------------------------------------------------------------------ a glider as it would be built

GOALS = {'distance_m': ('Distance', 'm'), 'duration_s': ('Time in the air', 's')}


def _mission(design) -> bool:
    return isinstance(design, dict) and isinstance(design.get('elite'), dict) and isinstance(design.get('requirements'), dict)


class Built(_Plain):
    kind: Literal['glider-build']
    requirements: dict
    parameters: dict
    placement: dict = {}
    calibration: dict | None = None


def _glider(kind, parts: dict, req, cfg: dict, placement: dict):
    from ..aircraft.glider.shapes import wing_from_parameters
    from ..gliders.model.components import FuselageParams, TailParams
    wing, fuselage, tail = ({'id': name, **parts[key]} for name, key in (('W01', 'wing'), ('F01', 'fuselage'), ('T01', 'tail')))
    return kind(wing_from_parameters(wing, req), FuselageParams(**fuselage), TailParams(**tail), cfg, **placement)


def _elite(design: dict, req, calibration: dict, process: str) -> tuple[dict, dict]:
    """The design as Mirum keeps one, balanced and trimmed here, and what was found."""
    from dataclasses import asdict

    from ..aircraft.core import digest
    from ..aircraft.glider.model import SizedGlider, configuration, evaluate_candidate
    from ..gliders.design_spec import placement
    from ..gliders.limits import finite_json
    request, cfg = configuration(req, calibration, process)
    it = _glider(SizedGlider, design['parameters'], req, cfg, design.get('placement') or {})
    found = evaluate_candidate(it, request, req, calibration, process)
    same = {'process': process, 'parameters': {'wing': asdict(it.wing), 'fuselage': asdict(it.fuse), 'tail': asdict(it.tail)}, 'placement': placement(it)}
    return finite_json({'elite_id': digest(finite_json(same))[:16], 'result': found, **same}), found


def _programs() -> None:
    from ..aircraft.aero.native import NativeFailure, resolve
    for name in ('xfoil', 'avl'):
        try:
            resolve(name)
        except NativeFailure:
            raise DesignError(f'A second opinion needs {name.upper()}: on the PATH or in UYAN_{name.upper()}_BIN') from None


def _second(elite: dict, final: dict, req, calibration: dict, folder: Path) -> dict:
    """The same glider, held as it is, by XFOIL, a lifting line and AVL."""
    from ..aircraft.aero import verification
    from ..aircraft.aero.contracts import installed_geometry
    from ..aircraft.glider.comparison import FixedHardwareGlider
    from ..aircraft.glider.model import configuration, evaluate_candidate
    request, cfg = configuration(req, calibration, elite['process'])
    it = _glider(FixedHardwareGlider, elite['parameters'], req, cfg, final)
    it.frozen_spar = it.spar()
    first = evaluate_candidate(it, request, req, calibration, elite['process'], fixed_geometry=True)
    if not first['valid']:
        raise ValueError(f'held as it is, it does not fly: {first["fail_reasons"]}')
    return {'first': first['objective_value'], **verification.arm(installed_geometry(it, req, calibration, elite['process']), it, first, req, calibration, folder)}


def _closed(report: dict) -> list:
    """The checks on what was built and measured. A failure that no check knows gets its own."""
    closure = report['closure']
    against, out = list(closure['failures']), []
    flown, spar = closure.get('reanalysis') or {}, closure.get('spar_structure') or {}

    def check(name, begins, says):
        mine = [f for f in against if f.startswith(begins)]
        against[:] = [f for f in against if f not in mine]
        out.append({'name': name, 'passed': not mine, 'says': '. '.join(filter(None, [says, *mine]))})
    if 'mass_relative_error' in closure:
        check('Its parts weigh what was planned', 'measured aircraft mass', f'{closure["measured_mass_kg"] * 1000:.1f} g, {closure["mass_relative_error"]:.1%} off, at most 5%')
        check('It flies with the weight and balance of its parts', ('measured-mass aerodynamic', 'measured-mass trim'), '' if not flown.get('valid') else f'static margin {flown["static_margin"]:.1%}, lift coefficient {flown["CL_trim"]:.2f} of {flown["CLmax_est"]:.2f}')
        check('Its spar lies inside the wing', 'delivered spar', f'{closure["spar_enclosure"]["max_outside_m"] * 1000:.2f} mm outside at the most')
        check('Its spar stands the launch', 'measured spar fails', f'{closure["measured_spar_stress_pa"] / 1e6:.0f} MPa, half of the strength of its carbon is {(flown.get("spar") or {}).get("allowable_with_sf_pa", 200e6) / 1e6:.0f}' + (f'. {"; ".join(spar["failures"])}' if spar.get('failures') else ''))
        check('It keeps to its greatest size', 'delivered mesh exceeds', '')
    return out + [{'name': f[:1].upper() + f[1:], 'passed': False, 'says': ''} for f in against]


def build(design: dict, folder, say, *, second_opinion: bool = False) -> Report:
    from ..aircraft.glider.calibration import initial
    from ..aircraft.glider.requirements import GliderMissionRequirements
    from ..aircraft.glider.service import build_design
    saved = _mission(design)
    asked = design if saved else _known(Built, design).model_dump()
    req = _known(GliderMissionRequirements, asked['requirements'], 'requirements')
    calibration = asked.get('calibration') or initial()
    goal, unit = GOALS[req.objective]
    if second_opinion:
        if req.construction != 'screening_oml':
            raise DesignError('A second opinion is for requirements.construction "screening_oml" alone')
        _programs()
    try:
        if saved:
            elite = asked['elite']
            found = elite['result']
        else:
            if req.process == 'auto':
                raise DesignError('requirements.process: say how it is built, one of sheet_foam, balsa, fdm_lwpla, fdm_pla, hybrid')
            say('Balancing it and letting it glide')
            elite, found = _elite(asked, req, calibration, req.process)
        if not found['valid']:
            return Report('Glider as it would be built', [], [{'name': 'It flies and can be built', 'passed': False, 'says': found['fail_reasons']}], 'Its parts were not made, since it already breaks a limit.', data={'result': elite['result']})
        say('Making its parts, measuring them and flying it again')
        with tempfile.TemporaryDirectory(prefix='uyan-') as spare:
            parts = Path(folder or spare) / 'parts'
            parts.mkdir()
            report = build_design(req, calibration, elite, parts)
            (parts / 'bundle.zip').unlink()
            final = json.loads((parts / 'design.json').read_text())
            told = _closed(report)
            facts = []
            if bands := (report.get('uncertainty') or {}).get('bands', {}).get(req.objective):
                facts.append((goal, f'{bands["p50"]:.0f} {unit}, and between {bands["p10"]:.0f} and {bands["p90"]:.0f} {unit} in eight cases of ten'))
            if req.minimum_performance is not None:
                told.append({'name': f'{goal} reaches what was asked', 'passed': report['minimum_performance_passed'], 'says': f'at least {req.minimum_performance:g} {unit} in nine cases of ten'})
            flown = report['closure'].get('reanalysis') or {}
            if flown.get('glide_speed_m_s'):
                facts += [('Speed', f'{flown["glide_speed_m_s"]:.1f} m/s'), ('Weighs', f'{report["closure"]["measured_mass_kg"] * 1000:.0f} g, in {len(report["closure"]["parts"])} parts'), ('Carbon rod', f'{flown["spar"]["diameter_m"] * 1000:g} mm across, {flown["spar"]["span_m"] * 1000:.0f} mm long')]
            if (gap := report.get('reference_gap')) is not None:
                facts.append(('Against what was hoped for', f'{gap:.0f} {unit} short of {req.reference_target:g}' if gap else f'reaches {req.reference_target:g} {unit}'))
            other = None
            if second_opinion:
                say('Asking XFOIL and AVL, which takes a few minutes')
                other = _asked_twice(elite, final['final_placement'], req, calibration, parts.parent / 'second-opinion', facts, told, goal, unit)
    except (KeyError, TypeError) as exc:
        raise DesignError(f'Not a glider that Mirum saved: {type(exc).__name__} {exc}') from None
    except ValueError as exc:
        if isinstance(exc, DesignError):
            raise
        raise DesignError(str(exc)) from None
    files = []
    if folder:
        again = {'kind': 'glider-build', 'requirements': {**final['requirements'], 'process': elite['process']}, 'parameters': elite['parameters'], 'placement': final['final_placement'], 'calibration': calibration}
        (folder / 'glider-build.json').write_text(json.dumps(again, indent=1) + '\n', encoding='utf-8')
        files = [('glider-build.json', 'the glider as it was set, to change and test again'), ('parts', 'its parts as STL, for a look and not for printing')] + ([('second-opinion', 'what XFOIL and AVL were given and said')] if other else [])
    return Report('Glider as it would be built', facts, told, 'A prediction that no flight has tested: how far off it can be is judged, not measured. Glue, twisting, gusts, landing and how the foam hands its load to the rods were not proved. The parts are outer shapes, not files for a printer.',
                  data={'report': report, **({'second_opinion': other} if other else {})}, files=files)


def _asked_twice(elite, final, req, calibration, folder, facts, told, goal, unit) -> dict:
    try:
        other = _second(elite, final, req, calibration, folder)
    except (ValueError, OSError) as exc:
        told.append({'name': 'XFOIL and AVL find that it flies and rights itself', 'passed': False, 'says': str(exc)[:300]})
        return {'state': 'failed', 'reason': str(exc)}
    second, off = other['performance']['objective_value'], other['error']['absolute_bound']
    facts.append((f'{goal} by XFOIL, a lifting line and a slender body', f'{second:.0f} {unit}, give or take {off:.0f}; the first way gave {other["first"]:.0f} {unit}'))
    told.append({'name': 'XFOIL and AVL find that it flies and rights itself', 'passed': True, 'says': f'static margin {other["stability"]["static_margin"]:.1%}'})
    return other


def reference_gliders(say):
    """Mirum's three reference gliders with XFOIL and AVL: whether the checks pass a sound one and refuse one that is tail-heavy."""
    from ..aircraft.aero.native import NativeFailure, resolve
    from ..aircraft.aero.qualification import REFERENCE_FILES, run_reference
    try:
        for name in ('xfoil', 'avl'):
            resolve(name)
    except NativeFailure:
        yield 'Left out: this needs XFOIL and AVL, on the PATH or in UYAN_XFOIL_BIN and UYAN_AVL_BIN.'
        return
    for case in REFERENCE_FILES:
        say(f'Working out the reference glider "{case}"')
        with tempfile.TemporaryDirectory(prefix='uyan-') as folder:
            found = run_reference(Path(folder) / case, case=case)
        if found['state'] != 'passed':
            yield f'{case}: failed, {found["failure"]["reason"]}'
            continue
        yield f'{case}: glides {found["performance"]["objective_value"]:.1f} m, static margin {found["stability"]["static_margin"]:.1%}; the same one made tail-heavy is refused'


# ------------------------------------------------------------------ a layout of its own kind

MESHES = {'coarse_resolution': 6, 'fine_resolution': 9}  # the finest that it takes: on 3 and 6 the answers for a swept wing lie a degree apart
LAYOUTS = {'tailless_swept': 'Swept wing without a tail', 'canard': 'Small wing in front', 'tandem': 'Two wings in a row'}
STATES = {'untrimmable': 'there is no angle at which it balances', 'ambiguous_equilibrium': 'it balances at more than one angle', 'nonpositive_lift': 'where it balances, it does not lift', 'speed_outside_envelope': 'it would have to fly at a speed that it is not made for',
          'static_stability_rejected': 'its static margin is outside its limits', 'equilibrium_residual_rejected': 'its balance was not found closely enough', 'inviscid_equilibrium': 'it balances'}


class Layout(_Plain):
    kind: Literal['layout'] = 'layout'
    family: Literal[tuple(LAYOUTS)]
    parameters: dict = {}
    altitude_m: Annotated[float, Field(ge=0, le=5000)] = 0.0


def _layout(design) -> bool:
    return _is('layout')(design) or isinstance(design, dict) and str(design.get('family')) in LAYOUTS and isinstance(design.get('parameters'), dict)


def layout(design: dict, folder, say) -> Report:
    from ..aircraft.glider import families
    from ..aircraft.glider.families import control_response, diagnostics
    from ..aircraft.glider.families.physics.mass import family_screening_properties
    d = _known(Layout, {k: v for k, v in design.items() if k not in ('builder_revision', 'aircraft_revision')})
    try:
        it = families.build(d.family, {**d.parameters, 'family': d.family})
    except ValidationError as exc:
        what = exc.errors()[0]
        raise DesignError(f'parameters.{".".join(str(x) for x in what["loc"])}: {what["msg"]}') from None
    except ValueError as exc:
        raise DesignError(str(exc)) from None
    record, weight = families.archive(it), family_screening_properties(it)
    say('Looking for the angle at which it balances, on a coarse and a fine mesh')
    found = diagnostics.diagnose(record, {'altitude_m': d.altitude_m, **MESHES})
    low, high = families.BUILDERS[d.family].STATIC_MARGIN
    fine = found['mesh_levels'][-1]
    flies = 'static_margin' in fine and fine['static_margin'] is not None
    facts = [('Weighs', f'{weight["mass_kg"] * 1000:.0f} g, balanced {weight["cg_m"][0] * 1000:.0f} mm behind its nose')]
    checks = [{'name': 'It balances by itself with its controls in the middle', 'passed': all(at['state'] in ('inviscid_equilibrium', 'static_stability_rejected') for at in found['mesh_levels']), 'says': '; '.join(dict.fromkeys(STATES.get(at['state'], at['state']) for at in found['mesh_levels']))}]
    answers = None
    if flies:
        facts += [('Flies', f'at {fine["speed_m_s"]:.1f} m/s, {fine["alpha_deg"]:.1f} degrees nose up')]
        checks += [{'name': 'It rights itself when its nose goes up or down', 'passed': low <= fine['static_margin'] <= high, 'says': f'static margin {fine["static_margin"]:.1%}, from {low:.0%} to {high:.0%}'},
                   {'name': 'A finer mesh says the same', 'passed': found['state'] == 'diagnostic_equilibrium', 'says': '' if 'mesh_changes' not in found else f'{found["mesh_changes"]["alpha_deg"]:.2f} degrees, {found["mesh_changes"]["relative_speed"]:.1%} in speed and {found["mesh_changes"]["static_margin"]:.1%} in margin apart'}]
        say('Moving each control a little')
        answers = control_response.sweep(record, {'altitude_m': d.altitude_m, 'alpha_deg': min(15.0, max(-10.0, fine['alpha_deg'])), 'speed_m_s': fine['speed_m_s'], **MESHES})
        for control in answers['mesh_levels'][-1]['channels']:
            per = [v * math.radians(1) for v in control['central_derivative_per_rad']['moment_geometry_nm']]
            way, much = ('pitch', per[1]) if control['symmetric'] else ('roll', per[0])
            facts.append((control['name'].replace('_', ' ').capitalize(), f'{much * 1000:+.2f} mNm of {way} for each degree down'))
    return Report(LAYOUTS[d.family], facts, checks, 'A first look without friction: no drag, so no glide, no letting go of the air, no body. Whether its controls are strong enough and how it moves after a push needs data that nobody has for it yet.', data={'mass': weight, 'balance': found, 'controls': answers})


# ------------------------------------------------------------------ how an aircraft moves after a push

MODES = {'short_period': 'Quick nodding (short period)', 'phugoid': 'Slow rise and fall (phugoid)', 'dutch_roll': 'Swaying (Dutch roll)', 'roll': 'Rolling (roll)', 'spiral': 'Turning in (spiral)'}
FREE = {'reference_point_m', 'alpha_range_deg', 'speed_range_m_s'}  # what a person may leave out


class Inertia(_Plain):
    Ixx: Plus
    Iyy: Plus
    Izz: Plus
    Ixz: Any = 0.0


class Delayed(_Plain):
    CL_alphadot: Any
    Cm_alphadot: Any
    CY_betadot: Any
    Cl_betadot: Any
    Cn_betadot: Any


class Least(_Plain):
    short_period_min_damping: Plus | None = None
    phugoid_min_damping: Any | None = None
    dutch_roll_min_damping: Plus | None = None
    roll_max_time_constant_s: Plus | None = None
    spiral_min_time_to_double_s: Plus | None = None


class AircraftDesign(_Plain):
    kind: Literal['aircraft']
    coefficients: dict
    mass_kg: Plus
    inertia_kg_m2: Inertia
    balance_m: Triple | None = None
    limits_deg: dict[str, Annotated[float, Field(gt=0, le=45)]] = {}
    speed_m_s: Plus | None = None
    trim_with: str | None = None
    delayed: Delayed | None = None
    limits: Least | None = None


def _aircraft(d: AircraftDesign):
    from ..aircraft.glider.families.physics import fixtures, mass
    known = set(fixtures.LinearAircraft.model_fields) - {'unsupported', 'nonfinite'}
    if odd := sorted(set(d.coefficients) - known):
        raise DesignError(f'coefficients.{odd[0]}: not one that is known')
    if missing := sorted(known - FREE - set(d.coefficients)):
        raise DesignError(f'coefficients.{missing[0]}: Field required')
    it = _known(fixtures.LinearAircraft, d.coefficients, 'coefficients')
    if set(d.limits_deg) != set(it.controls):
        raise DesignError(f'limits_deg: one for each control, {", ".join(sorted(it.controls)) or "of which there is none"}')
    i = d.inertia_kg_m2
    try:
        return it, mass.reference_rigid_body(d.mass_kg, d.balance_m or it.reference_point_m, [[i.Ixx, 0.0, -i.Ixz], [0.0, i.Iyy, 0.0], [-i.Ixz, 0.0, i.Izz]], source='the design file')
    except ValueError as exc:
        raise DesignError(f'inertia_kg_m2: {exc}') from None


def _trimmed(d: AircraftDesign, it, weight) -> dict:
    from ..aircraft.glider.families.physics import trim
    low, high = max(trim.BOUNDS['speed_m_s'][0], it.speed_range_m_s[0]), min(trim.BOUNDS['speed_m_s'][1], it.speed_range_m_s[1])
    up, down = min(trim.BOUNDS['alpha_deg'][1], it.alpha_range_deg[1]), max(trim.BOUNDS['alpha_deg'][0], it.alpha_range_deg[0])
    if not (low < high and down < up):
        raise DesignError('coefficients: the speeds and angles that they are for leave nothing to look at')
    start = min(max(2.0, down + 0.1 * (up - down)), up - 0.1 * (up - down))
    lift = max(0.05, it.CL0 + it.CLa * math.radians(start))
    guess = math.sqrt(2 * d.mass_kg * 9.80665 / (it.density_kg_m3 * it.area_m2 * lift))
    variables = [{'name': 'alpha_deg', 'lower': down, 'upper': up, 'initial': start}, {'name': 'pitch_deg', 'lower': -45.0, 'upper': 45.0, 'initial': start - 5}]
    fixed = {'beta_deg': 0.0, 'bank_deg': 0.0, **{f'control:{c}': 0.0 for c in it.controls}}
    if d.speed_m_s is None:
        variables.insert(0, {'name': 'speed_m_s', 'lower': low, 'upper': high, 'initial': min(max(guess, low * 1.001), high * 0.999)})
    else:
        if d.trim_with not in it.controls:
            raise DesignError(f'trim_with: a speed needs a control that holds it, one of {", ".join(sorted(it.controls)) or "none"}')
        if not low <= d.speed_m_s <= high:
            raise DesignError(f'speed_m_s: from {low:g} to {high:g}')
        fixed['speed_m_s'] = d.speed_m_s
        del fixed[f'control:{d.trim_with}']
        variables.append({'name': f'control:{d.trim_with}', 'lower': -d.limits_deg[d.trim_with], 'upper': d.limits_deg[d.trim_with], 'initial': 0.0})
    return trim.solve({'revision_sha256': it.revision, 'required': ['fixture_aero'], 'variables': variables, 'equations': ['Fz', 'Fx', 'My'], 'fixed': fixed,
                       'controls': [{'name': c, 'limit_deg': v, 'reserve_deg': 0.0} for c, v in d.limits_deg.items()], 'reference_chord_m': it.chord_m, 'reference_span_m': it.span_m}, it, weight)


def _motion(mode: dict) -> str:
    size = abs(mode['real_per_s'])
    pace = 'neither grows nor dies out' if size < 1e-9 else f'{"half" if mode["real_per_s"] < 0 else "twice"} as strong after {math.log(2) / size:.3g} s'
    return (f'every {2 * math.pi / mode["imag_rad_s"]:.3g} s, ' if mode['imag_rad_s'] > 1e-9 else '') + pace


def aircraft(design: dict, folder, say) -> Report:
    from ..aircraft.core import digest
    from ..aircraft.glider.families.physics import dynamics, stability
    d = _known(AircraftDesign, design)
    it, weight = _aircraft(d)
    say('Looking for steady flight, and pushing it a little every way')
    held = _trimmed(d, it, weight)
    if held['state'] != 'trimmed':
        return Report('Aircraft after a push', [], [{'name': 'It can fly steadily', 'passed': False, 'says': held['state'].replace('_', ' ')}], 'Without steady flight there is nothing to push.', data={'steady': held})
    at = held['flight_state']
    facts = [('Flies steadily', f'at {at["speed_m_s"]:.3g} m/s, {at["alpha_deg"]:.2f} degrees nose up, going down at {-held["flight_path_angle_deg"]:.2f} degrees')]
    if d.trim_with and d.speed_m_s:
        facts.append((f'Holds that with its {d.trim_with}', f'at {at["controls"][d.trim_with]:+.2f} degrees'))
    same = {'revision_sha256': it.revision, 'evidence': 'numerical_model', 'source': 'the design file', 'artifact_sha256': digest(design)}
    late = None if d.delayed is None else dynamics.UnsteadyCoefficients(**same, **d.delayed.model_dump(), speed_range_m_s=it.speed_range_m_s, alpha_range_deg=it.alpha_range_deg).at(held, {'area_m2': it.area_m2, 'chord_m': it.chord_m, 'span_m': it.span_m, 'density_kg_m3': it.density_kg_m3})
    moves = dynamics.linearize(held, model=it, mass=weight, required=('fixture_aero',), control_limits=[{'name': c, 'limit_deg': v} for c, v in d.limits_deg.items()], reference_span_m=it.span_m, reference_chord_m=it.chord_m, unsteady=late)
    if moves['state'] != 'computed':
        raise DesignError(f'How it moves cannot be worked out: {moves["state"].replace("_", " ")}')
    ask = (stability.mission_limits_requirement() if d.limits is None else stability.StabilityRequirement(derivation='mission_specification', artifact_sha256=digest(design), source='the design file', **d.limits.model_dump()))
    judged = stability.assess(moves, ask)
    checks = [{'name': 'It can fly steadily', 'passed': True, 'says': ''}]
    for mode, name in MODES.items():
        told = judged['modes'][mode]
        if told['state'] == 'not_identified':
            checks.append({'name': name, 'passed': False, 'says': 'cannot be told apart from the other motions'})
            continue
        good = told['state'] == 'met' or told['state'] == 'unassessed_missing_requirement' and told['real_per_s'] < 0
        limit = '' if told['criterion'] is None else {'roll': f', at most {told["criterion"]:g} s to settle', 'spiral': f', at least {told["criterion"]:g} s until twice as strong'}.get(mode, f', damping {told["damping_ratio"]:.3g}, at least {told["criterion"]:g}')
        facts.append((name, _motion(told)))
        checks.append({'name': name, 'passed': good, 'says': _motion(told) + limit})
    return Report('Aircraft after a push', facts, checks, 'Small pushes around steady flight, with the coefficients as they were given; they are taken for true. No stall, no bending, no gusts.' + ('' if d.delayed else ' How the air lags behind a quick change was not given, which shifts the quick nodding most.'),
                  data={'steady': held, 'moves': moves, 'judged': judged, 'mass': weight})


def boeing_747(say):
    """The published motions of a Boeing 747 at 40,000 ft and Mach 0.8 beside what the same equations give here."""
    from ..aircraft.glider.families.physics import dynamics, fixtures, trim
    r = fixtures.published_747()
    size = {'reference_span_m': 59.64, 'reference_chord_m': 8.32}
    held = trim.verify_equilibrium(revision_sha256=r['model'].revision, required=('reference_aero',), model=r['model'], mass=r['mass'], flight_state=r['flight_state'], controls={}, gravity_m_s2=r['g_m_s2'], source='published reference', **size)
    found = {m['mode']: m for m in dynamics.linearize(held, model=r['model'], mass=r['mass'], required=('reference_aero',), control_limits=[], unsteady=r['unsteady'], **size)['modes']}
    yield 'Boeing 747 at 40,000 ft and Mach 0.8, growth per second and turns in rad/s: here, and published (MIT 16.61, from Etkin and Reid)'
    for mode, name in MODES.items():
        mine, theirs = found[mode], r['published'][mode]
        show = lambda real, turn: f'{real:+.4f}' + (f' {turn:.4f}' if turn else '')  # noqa: E731
        yield f'{name:32} {show(mine["real_per_s"], mine["imag_rad_s"]):>15} {show(theirs["real"], theirs.get("imag")):>15}'


BUILD = {
    'kind': 'glider-build',
    'requirements': {'launch': {'method': 'drop', 'height_m': 10.0}, 'process': 'sheet_foam', 'construction': 'segmented_foam_wing_v1', 'constraints': {'payload': {'mass_kg': 0.06, 'diameter_m': 0.045, 'length_m': 0.06}}},
    'parameters': {
        'wing': {'style': 'polyhedral', 'span': 1.25, 'root_chord': 0.18, 'taper': 0.75, 'sweep_qc_deg': 0, 'dihedral_deg': 7, 'washout_deg': 1.5, 'incidence_deg': 2, 'naca': '2408'},
        'fuselage': {'style': 'pod_boom', 'length': 0.75, 'max_diameter': 0.07, 'nose_frac': 0.08, 'pod_frac': 0.38, 'boom_radius': 0.007, 'wing_station_in_pod': 0.5},
        'tail': {'kind': 'conventional', 'airfoil': '0008', 'h_span': 0.3, 'h_root_chord': 0.1, 'h_taper': 1, 'v_height': 0.12, 'v_root_chord': 0.11, 'v_taper': 0.9, 'v_sweep_le_deg': 20}}}
LAYOUT = {'kind': 'layout', 'family': 'tailless_swept', 'parameters': {'wing': {'span_m': 1.2, 'root_chord_m': 0.18, 'taper': 0.65, 'sweep_deg': 25.0, 'incidence_deg': 2.0, 'washout_deg': 2.0, 'dihedral_deg': 3.0, 'airfoil': '0012'}, 'reflex_fraction': 0.015,
                                                                         'inventory': {'areal_density_kg_m2': 0.35, 'equipment_mass_kg': 0.06, 'equipment_x_m': 0.22, 'body_mass_kg': 0.02, 'body_length_m': 0.7}}}
PUSHED = {
    'kind': 'aircraft', 'mass_kg': 0.5, 'inertia_kg_m2': {'Ixx': 0.0376, 'Iyy': 0.0097, 'Izz': 0.0472}, 'limits_deg': {'elevator': 20, 'aileron': 20},
    'coefficients': {'density_kg_m3': 1.225, 'area_m2': 0.3, 'chord_m': 0.2, 'span_m': 1.5, 'CL0': 0.3, 'CLa': 5.0, 'CLq': 6.0, 'CD0': 0.02, 'k': 0.05, 'Cm0': 0.05, 'Cma': -1.5, 'Cmq': -12.0, 'CYb': -0.3, 'CYp': 0.0, 'CYr': 0.15,
                     'Clb': -0.08, 'Clp': -0.45, 'Clr': 0.1, 'Cnb': 0.07, 'Cnp': -0.03, 'Cnr': -0.08, 'controls': {'elevator': {'CL': 0.4, 'Cm': -1.2}, 'aileron': {'Cl': 0.25, 'Cn': -0.01}}}}

BENCHES = [
    Bench('glider-build', 'Glider as it would be built', 'How far a small glider gets once its parts are made and weighed, how sure that is, and whether its spar stands the launch.', build, lambda d: _mission(d) or _is('glider-build')(d), files=('glider-build.json',), example=BUILD, against=reference_gliders,
          options=(('--second-opinion', {'action': 'store_true', 'help': 'also ask XFOIL and AVL, which takes some minutes'}),)),
    Bench('layout', 'Aircraft without a usual tail', 'Whether a swept wing without a tail, a small wing in front or two wings in a row balance, and what their controls do.', layout, _layout, example=LAYOUT),
    Bench('aircraft', 'Aircraft after a push', 'How an aircraft moves after a push and whether that dies out, from its coefficients.', aircraft, _is('aircraft'), example=PUSHED, against=boeing_747),
]
