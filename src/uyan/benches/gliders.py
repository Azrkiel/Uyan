"""A small glider without an engine: does it balance, trim and right itself, and how far does it glide."""
from __future__ import annotations

import json

from ..bench import Bench, DesignError, Report

PARTS = {'wing', 'fuselage', 'tail'}
NOTE = 'A prediction from fast methods for small, slow wings, and never compared with a flight. Still air at sea level. Strength, launch, gusts, bending wings and landing were not looked at.'


def _parts(design) -> bool:
    return isinstance(design, dict) and isinstance(design.get('parameters'), dict) and PARTS <= set(design['parameters'])


def knows(design) -> bool:
    """A glider as Uyan writes one, one that Mirum's search found, or the report of one that Mirum worked out."""
    return isinstance(design, dict) and design.get('kind', 'glider') == 'glider' and ('kind' in design or _parts(design) or _parts(design.get('design')))


def known(design: dict):
    from pydantic import ValidationError

    from ..gliders.design_spec import DesignSpec, from_candidate
    try:
        if _parts(design.get('design')):
            return DesignSpec.model_validate(design['design'])
        if 'wing_le_x_m' in design or 'rank' in design:
            return from_candidate(design)
        return DesignSpec.model_validate({k: v for k, v in design.items() if k != 'kind'})
    except ValidationError as exc:
        what = exc.errors()[0]
        where = '.'.join(str(x) for x in what['loc'])
        raise DesignError(f'{where + ": " if where else ""}{what["msg"]}') from None
    except (KeyError, TypeError, AttributeError) as exc:
        raise DesignError(f'Not a glider that Mirum saved: {type(exc).__name__} {exc}') from None


def _asked(found: dict, spec, limits: dict) -> list:
    """(what is checked, how the reasons against it begin, its numbers), for all that was worked out."""
    low, high = limits['h_tail_volume_range'], limits['v_tail_volume_range']
    rows = [
        ('Its wing is not too slender', ('aspect ratio',), f'{found["aspect_ratio"]:.1f} times as long as wide, at most {limits["max_aspect_ratio"]:g}'),
        ('Its wing tips can be built', ('tip chord',), f'at least {limits["min_tip_chord_m"] * 1000:g} mm'),
        ('Its tail has the right size', ('horizontal tail volume', 'vertical tail volume'), f'volumes {found["Vh"]:.2f} and {found["Vv"]:.3f}, from {low[0]:g} to {low[1]:g} and from {high[0]:g} to {high[1]:g}'),
        ('Its wing and tail have room', ('tail arm', 'wing and tail', 'wing hangs', 'T-tail fin'), f'tail {found["tail_arm_over_mac"]:.1f} wing widths behind, at least {limits["min_tail_arm_over_mac"]:g}'),
        ('Its payload fits', ('payload',), f'{spec.request.payload_mass_kg * 1000:.0f} g'),
        ('It is light enough', ('too heavy', 'wing loading'), f'{found.get("mass_kg", found["mass_no_ballast_kg"]) * 1000:.0f} g, at most {limits["max_total_mass_kg"] * 1000:.0f} g'),
    ]
    if 'L_over_D' not in found:
        return rows
    low, high = limits['tail_incidence_range_deg']
    return rows + [
        ('It balances without much ballast', ('needs too much nose ballast',), f'{found["ballast_kg"] * 1000:.0f} g in the nose, at most {limits["max_ballast_fraction"]:.0%} of its weight'),
        ('It flies by itself once its tail is set', ('cannot trim', 'trim solver', 'trimmed lift'), f'tail at {found["tail_incidence_deg"]:+.1f} degrees, from {low:g} to {high:g}'),
        ('It keeps clear of letting go of the air', ('trims too close',), f'lift coefficient {found["CL_trim"]:.2f} of {found["CLmax_est"]:.2f}, at most {limits["stall_margin"]:.0%}'),
        ('It rights itself when its nose goes up or down', ('pitch unstable', 'loses pitch', 'static margin'), f'static margin {found["static_margin"]:.1%}, from {limits["static_margin_min"]:.0%} to {limits["static_margin_max"]:.0%}'),
        ('It rights itself when it rolls or turns', ('no dihedral', 'no weathercock', 'roll mode', 'Dutch roll', 'spiral'), f'swaying dies out with damping {found["dutch_roll_zeta"]:.2f}, at least {limits["dutch_roll_min_damping"]:g}; {_spiral(found)}'),
        ('It is slow enough', ('glide/landing speed',), f'{found["glide_speed_m_s"]:.1f} m/s, at most {limits["max_glide_speed_m_s"]:g}'),
        ('Its air is not too thin for the method', ('Reynolds',), f'Reynolds number {found["reynolds_mac"]:,.0f}, at least {limits["min_reynolds"]:,}'),
        ('It keeps to its greatest size', ('assembled geometry',), f'at most {spec.request.max_length_m:g} m long and {spec.request.max_wingspan_m:g} m wide'),
    ]


def _spiral(found: dict) -> str:
    twice = found['spiral_time_to_double_s']
    return 'a turn flattens by itself' if twice == float('inf') else f'a turn gets twice as steep in {twice:.0f} s'


def checks(found: dict, spec, limits: dict) -> list:
    reasons, out = [r for r in found['fail_reasons'].split('; ') if r], []
    for name, begins, says in _asked(found, spec, limits):
        against = [r for r in reasons if r.startswith(begins)]
        reasons = [r for r in reasons if r not in against]
        out.append({'name': name, 'passed': not against, 'says': '. '.join([says, *against])})
    return out + [{'name': r[:1].upper() + r[1:], 'passed': False, 'says': ''} for r in reasons]


def _at(spec, glider) -> Report:
    """The forces at one speed and angle, with the glider as it is given."""
    from ..gliders.flight_conditions import evaluate_conditions
    try:
        found = evaluate_conditions(glider, spec)
    except ValueError as exc:
        raise DesignError(str(exc)) from None
    at = found['operating_conditions']
    facts = [('At', f'{at["airspeed_m_s"]:g} m/s, {at["alpha_deg"]:g} degrees nose up, {at["beta_deg"]:g} degrees sideways, {at["altitude_m"]:g} m high'),
             ('Lifts', f'{found["lift_N"]:.3f} N, {found["lift_to_weight"]:.0%} of its weight'), ('Drags', f'{found["drag_N"]:.3f} N'), ('Is pushed sideways', f'{found["side_force_N"]:+.3f} N'),
             ('Is turned', f'{found["roll_moment_Nm"]:+.4f} Nm in roll, {found["pitch_moment_Nm"]:+.4f} in pitch, {found["yaw_moment_Nm"]:+.4f} in yaw'), ('Weighs', f'{found["mass_kg"] * 1000:.0f} g'), ('Reynolds number', f'{found["reynolds_mac"]:,.0f}')]
    return Report('Glider at one speed and angle', facts, [{'name': w[:1].upper() + w[1:], 'passed': False, 'says': ''} for w in found['warnings']],
                  'The forces as it is given, without balancing or trimming it, so they do not say that it can fly like this. From fast methods, never compared with a flight.', data=found)


def glider(design: dict, folder, say) -> Report:
    from ..gliders.design_spec import placement
    from ..gliders.limits import admissible, finite_json
    from ..gliders.model.analysis import evaluate
    spec = known(design)
    it = spec.build()
    if spec.flight_conditions.mode == 'specified':
        say('Working out the forces')
        return _at(spec, it)
    say('Balancing it, setting its tail and letting it glide')
    found = admissible(it, spec.request, evaluate(it))
    if found['fail_reasons'].startswith('analysis error'):
        raise DesignError(f'This glider cannot be worked out: {found["fail_reasons"].split(": ", 2)[-1]}')
    facts = [('Wing', f'{found["wing_span_m"]:.2f} m across, {found["wing_area_m2"]:.3f} m2')]
    flies = 'L_over_D' in found
    if flies:
        facts = [('Glides', f'{found["L_over_D"]:.1f} m for each metre down'), (f'From {spec.request.launch_height_m:g} m up', f'{found["glide_distance_m"]:.0f} m in {found["time_aloft_s"]:.0f} s'), ('Speed', f'{found["glide_speed_m_s"]:.1f} m/s, sinking {found["sink_rate_m_s"]:.2f} m/s'), *facts,
                 ('Weighs', f'{found["mass_kg"] * 1000:.0f} g, {found["ballast_kg"] * 1000:.0f} g of it ballast in the nose'), ('Balances', f'{found["cg_x_m"] * 1000:.0f} mm behind its nose'),
                 ('Set its wing and tail', f'front of the wing {found["wing_le_x_m"] * 1000:.0f} mm behind the nose, tail at {found["tail_incidence_deg"]:+.2f} degrees')]
    told = checks(found, spec, it.cfg['limits'])
    files = []
    if folder and flies:
        ready = spec.model_dump() | {'placement': placement(it)}
        (folder / 'glider.json').write_text(json.dumps({'kind': 'glider', **ready}, indent=1) + '\n', encoding='utf-8')
        files = [('glider.json', 'the glider with its wing, payload, ballast and tail as they were set, to change and test again')]
    return Report('Glider', facts, told, NOTE if flies else 'Its shape breaks a limit already, so the air was not worked out.', data=finite_json(found), files=files)


EXAMPLE = {
    'kind': 'glider',
    'parameters': {
        'wing': {'style': 'tapered', 'span': 1.1, 'root_chord': 0.15, 'taper': 0.6, 'sweep_qc_deg': 0, 'dihedral_deg': 7, 'washout_deg': 1.5, 'incidence_deg': 2, 'naca': '2408'},
        'fuselage': {'style': 'pod_boom', 'length': 0.75, 'max_diameter': 0.07, 'nose_frac': 0.08, 'pod_frac': 0.38, 'boom_radius': 0.007, 'wing_station_in_pod': 0.5},
        'tail': {'kind': 'conventional', 'airfoil': '0008', 'h_span': 0.32, 'h_root_chord': 0.08, 'h_taper': 1, 'v_height': 0.12, 'v_root_chord': 0.09, 'v_taper': 0.7, 'v_sweep_le_deg': 20}},
    'request': {'launch_height_m': 10, 'payload_mass_kg': 0.06, 'payload_diameter_m': 0.045, 'payload_length_m': 0.06},
}

BENCHES = [Bench('glider', 'Glider', 'How far a small glider glides, how to balance it and set its tail, and whether it rights itself.', glider, knows, files=('glider.json', 'design.json'), example=EXAMPLE)]
