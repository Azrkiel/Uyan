"""The air around a smooth body, an aerofoil's lift and drag, and a wing with the spar that has to carry it."""
from __future__ import annotations

import math
import tempfile
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..bench import Bench, DesignError, Report

DENSITY = 1.2  # kg/m3, at the 20 C that ``panels.NU`` is for
STATIONS = 41  # along the whole span, for the lifting line

Plus = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Any = Annotated[float, Field(allow_inf_nan=False)]


class _Plain(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Station(_Plain):
    x: Any
    width: Any
    top: Any
    bottom: Any
    wide: Any
    top_power: Any = 2.0
    bottom_power: Any = 2.0


class BodyDesign(_Plain):
    kind: Literal['body']
    stations: list[Station]
    round_nose: bool = True
    round_tail: bool = False
    speed_ms: Annotated[float, Field(ge=1, le=100)] = 20.0
    rough_from_mm: Plus | None = None
    most_drag_n: Plus | None = None
    least_downforce_n: Any | None = None


class AirfoilDesign(_Plain):
    kind: Literal['airfoil']
    naca: Annotated[str, Field(pattern=r'^\d{4}$')] | None = None
    points: list[tuple[Any, Any]] | None = None
    reynolds: Annotated[float, Field(ge=1e4, le=1e9)] = 1e6
    mach: Annotated[float, Field(ge=0, lt=0.9)] = 0.0
    n_crit: Annotated[float, Field(ge=1, le=14)] = 9.0
    from_deg: Annotated[float, Field(ge=-20, le=30)] = 0.0
    to_deg: Annotated[float, Field(ge=-20, le=30)] = 15.0
    step_deg: Annotated[float, Field(ge=0.05, le=5)] = 0.5
    least_lift: Plus | None = None
    least_lift_over_drag: Plus | None = None


class Rib(_Plain):
    y_m: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    chord_m: Plus
    x_m: Any = 0.0
    z_m: Any = 0.0
    twist_deg: Annotated[float, Field(ge=-20, le=20)] = 0.0


class Spar(_Plain):
    cap_area_m2: Plus
    web_thickness_m: Plus
    webs: Annotated[int, Field(ge=1)] = 2
    material: str = 'AL2024-T3'


class WingDesign(_Plain):
    kind: Literal['wing']
    ribs: Annotated[list[Rib], Field(min_length=2)]
    thickness_to_chord: Annotated[float, Field(gt=0, lt=0.5)]
    lift_per_rad: Annotated[float, Field(gt=1, lt=10)] = 2 * math.pi
    zero_lift_deg: Annotated[float, Field(ge=-15, le=15)] = 0.0
    most_lift: Plus = 1.5
    mass_kg: Plus
    speed_ms: Plus
    altitude_m: Annotated[float, Field(ge=0, le=20000)] = 0.0
    category: Literal['normal', 'utility', 'acrobatic'] = 'normal'
    spar: Spar


def _known(model, design):
    try:
        return model.model_validate(design)
    except ValidationError as exc:
        what = exc.errors()[0]
        where = '.'.join(str(x) for x in what['loc'])
        raise DesignError(f'{where + ": " if where else ""}{what["msg"]}') from None


def _is(kind: str):
    return lambda design: isinstance(design, dict) and design.get('kind') == kind


# ------------------------------------------------------------------ a smooth body

def body(design: dict, folder, say, **_) -> Report:
    from ..air import law, panels
    d = _known(BodyDesign, design)
    try:
        shape = law.Body([law.Station(**s.model_dump()) for s in d.stations], round_nose=d.round_nose, round_tail=d.round_tail)
    except law.LawError as exc:
        raise DesignError(str(exc)) from None
    found = panels.air(shape, trip_mm=d.rough_from_mm, speed=d.speed_ms)
    push = DENSITY / 2 * d.speed_ms**2 / 1e6  # N for each mm2
    drag, down = found.drag_area * push, -found.lift_area * push
    share = {'skin friction': found.friction, 'pressure that does not come back': found.form, 'behind a flat tail': found.base, 'its two vortices': found.vortex}
    checks = []
    if d.most_drag_n is not None:
        checks.append({'name': 'Drag is no more than allowed', 'passed': drag <= d.most_drag_n, 'says': f'{drag:.4g} N, limit {d.most_drag_n:g}'})
    if d.least_downforce_n is not None:
        checks.append({'name': 'The air presses it down enough', 'passed': down >= d.least_downforce_n, 'says': f'{down:.4g} N, at least {d.least_downforce_n:g} asked for'})
    facts = [('Length', f'{shape.length:g} mm'), ('Volume', f'{shape.volume() / 1000:.4g} cm3'), (f'Drag at {d.speed_ms:g} m/s', f'{drag:.4g} N'), ('Drag area', f'{found.drag_area:.4g} mm2'), ('Made of', ', '.join(f'{v / found.drag_area:.0%} {k}' for k, v in share.items() if v > 0.005 * found.drag_area)),
             ('The air presses it down with' if down > 0 else 'The air lifts it with', f'{abs(down):.3g} N'), ('The layer on the skin turns rough at', f'{found.transition_x:.4g} mm'), ('Skin that the air lets go of', f'{found.let_go:.0%}')]
    return Report('Smooth body over a moving track', facts, checks, 'A quick estimate. Beside 3D flow solutions of four car bodies it was 6 to 11 % off on calm ones and 28 % too low on one that sucks itself to the track. Not compared with a wind tunnel. It sees no wheels, gaps or details.',
                  data={'drag_n': drag, 'down_n': down, 'drag_area_mm2': found.drag_area, 'friction_mm2': found.friction, 'form_mm2': found.form, 'base_mm2': found.base, 'vortex_mm2': found.vortex, 'lift_area_mm2': found.lift_area, 'pitch_volume_mm3': found.pitch_volume, 'wetted_mm2': found.wetted, 'transition_x_mm': found.transition_x, 'let_go': found.let_go})


# ------------------------------------------------------------------ an aerofoil, with XFOIL

def outline(points: list) -> list:
    """Points round a section in any size, as XFOIL reads them: one long, from the trailing edge over the top to the nose and back below."""
    if len(points) < 20:
        raise DesignError('points: at least 20, in order round the section from its trailing edge')
    left, right = min(p[0] for p in points), max(p[0] for p in points)
    turn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]])) / 2
    if right - left <= 0 or abs(turn) < 1e-3 * (right - left) ** 2:
        raise DesignError('points: this outline has no thickness')
    if min(points[0][0], points[-1][0]) < right - 0.05 * (right - left):
        raise DesignError('points: the first and the last have to be at the trailing edge')
    nose = min(points)[1]
    return [((x - left) / (right - left), (y - nose) / (right - left)) for x, y in (points if turn > 0 else reversed(points))]


def airfoil(design: dict, folder, say, *, xfoil: str | None = None) -> Report:
    from ..air import airfoil as foil
    from ..air.lifting_line import lift_curve_slope_and_alpha0
    d = _known(AirfoilDesign, design)
    if (d.naca is None) == (d.points is None):
        raise DesignError('Give either "naca", four digits, or "points", the outline of a section')
    if d.to_deg <= d.from_deg:
        raise DesignError('to_deg has to be above from_deg')
    asked = {'alpha_start': d.from_deg, 'alpha_end': d.to_deg, 'alpha_step': d.step_deg, 'reynolds': d.reynolds, 'mach': d.mach, 'n_crit': d.n_crit}
    say('Running XFOIL')
    with tempfile.TemporaryDirectory() as where:
        try:
            if d.naca:
                found, name = foil.analyze_naca(d.naca, 1000.0, asked, xfoil_bin=xfoil, work_dir=where, timeout_s=120), f'NACA {d.naca}'
            else:
                name = 'own shape'
                foil._write_dat(outline(d.points), name, str(Path(where) / 'shape.dat'))
                found = foil.run_xfoil_polar('shape.dat', asked, xfoil_bin=xfoil, work_dir=where, timeout_s=120)
        except foil.XfoilNotFoundError:
            raise DesignError('This test needs XFOIL, a free program from MIT, and it is not installed. Put it on the PATH, or name it with --xfoil or in UYAN_XFOIL_BIN') from None
        except foil.XfoilRunError as exc:
            raise DesignError(str(exc)) from None
    k = max(range(len(found['alpha'])), key=lambda i: found['L_D'][i])
    wanted = round((d.to_deg - d.from_deg) / d.step_deg) + 1
    checks = [{'name': 'XFOIL found an answer at nearly every angle', 'passed': found['converged_count'] >= 0.7 * wanted, 'says': f'{found["converged_count"]} of {wanted}'}]
    if d.least_lift is not None:
        checks.append({'name': 'Lifts enough at its best', 'passed': max(found['Cl']) >= d.least_lift, 'says': f'{max(found["Cl"]):.3f}, at least {d.least_lift:g} asked for'})
    if d.least_lift_over_drag is not None:
        checks.append({'name': 'Lifts enough for its drag', 'passed': found['L_D'][k] >= d.least_lift_over_drag, 'says': f'{found["L_D"][k]:.1f}, at least {d.least_lift_over_drag:g} asked for'})
    facts = [('Reynolds number', f'{d.reynolds:.3g}'), ('Greatest lift coefficient seen', f'{max(found["Cl"]):.3f}'), ('Lets go at', 'not within these angles' if found['stall_alpha'] is None else f'{found["stall_alpha"]:g} degrees'), ('Most lift for its drag', f'{found["L_D"][k]:.1f}, at {found["alpha"][k]:g} degrees'), ('Least drag coefficient', f'{min(found["Cd"]):.5f}')]
    try:
        slope, zero = lift_curve_slope_and_alpha0(found['alpha'], found['Cl'])
        facts += [('Lift for each radian, for a wing', f'{slope:.3f}'), ('No lift at, for a wing', f'{zero:.2f} degrees')]
    except ValueError:
        pass
    lines = ['angle   lift     drag      moment', *(f'{a:5.2f}  {c:6.4f}  {x:8.5f}  {m:8.4f}' for a, c, x, m in zip(found['alpha'], found['Cl'], found['Cd'], found['Cm']))]
    return Report(f'Aerofoil, {name}', facts, checks, 'XFOIL: a flat slice of an endless wing in smooth air. It sees no tips, and past the angle where the air lets go it is a guess.', data={k: v for k, v in found.items() if k not in ('dat_path', 'polar_path', 'chord_mm')}, lines=lines)


# ------------------------------------------------------------------ a wing and its spar

def _whole_span(d: WingDesign, half: float) -> tuple[list, list]:
    """Chord and twist where the lifting line asks for them: from tip to tip, close together near the tips."""
    import numpy as np
    at = half * np.abs(np.cos(np.pi * np.arange(1, STATIONS + 1) / (STATIONS + 1)))
    y = [r.y_m for r in d.ribs]
    return np.interp(at, y, [r.chord_m for r in d.ribs]).tolist(), np.interp(at, y, [r.twist_deg for r in d.ribs]).tolist()


def _few(ribs: list, most: int = 12) -> list:
    """No more ribs than AVL can lay its vortices between: the ends, then each time the rib that a straight edge between its neighbours misses by most."""
    if len(ribs) <= most:
        return ribs
    import numpy as np
    y, chord = (np.array([getattr(r, part) for r in ribs]) for part in ('y_m', 'chord_m'))
    shape = np.array([[r.x_m, r.z_m, r.chord_m, r.chord_m * math.radians(r.twist_deg)] for r in ribs]).T
    kept = [0, len(ribs) - 1]
    while len(kept) < most:
        off = sum(abs(line - np.interp(y, y[kept], line[kept])) for line in shape)
        off[np.min(np.abs(y[:, None] - y[kept]), axis=1) < 0.01 * y[-1]] = -1.0  # too near another rib for a vortex of its own
        if off.max() < 1e-9 * chord.max():
            break
        kept = sorted([*kept, int(off.argmax())])
    return [ribs[k] for k in kept]


def wing(design: dict, folder, say, *, avl: str | None = None) -> Report:
    from ..air import avl as vortices
    from ..air import structures
    from ..air.lifting_line import prandtl_lifting_line
    d = _known(WingDesign, design)
    ribs = d.ribs
    if ribs[0].y_m != 0 or any(b.y_m <= a.y_m for a, b in zip(ribs, ribs[1:])):
        raise DesignError('ribs: from the middle of the wing, where y_m is 0, outwards to the tip')
    half = ribs[-1].y_m
    area = sum((a.chord_m + b.chord_m) * (b.y_m - a.y_m) for a, b in zip(ribs, ribs[1:]))  # both halves
    box = {'chord_root_m': ribs[0].chord_m, 'thickness_to_chord': d.thickness_to_chord, 'cap_area_m2': d.spar.cap_area_m2, 'spar_web_thickness_m': d.spar.web_thickness_m, 'n_spars': d.spar.webs}
    flight = {'mtow_kg': d.mass_kg, 'cruise_alt_m': d.altitude_m, 'cruise_speed_ms': d.speed_ms, 'category': d.category, 'cl_max': d.most_lift}
    air = structures.isa_atmosphere(d.altitude_m)
    chords, twists = _whole_span(d, half)

    def lifts(angle):
        return prandtl_lifting_line(chords, twists, d.lift_per_rad, d.zero_lift_deg, 2 * half, angle, d.speed_ms, air['density_kgm3'], n_fourier_terms=STATIONS)
    low, high = lifts(0.0)['CL_3D'], lifts(5.0)['CL_3D']
    slope = (high - low) / 5  # the lifting line is straight
    flight['lift_curve_slope'] = math.degrees(slope)
    try:
        loads = structures.analyze_wing_structure(flight, {'area_m2': area, 'span_m': 2 * half}, box, material=d.spar.material)
    except (structures.StructuralInputError, KeyError) as exc:
        raise DesignError(str(exc.args[0])) from None
    need = loads['cl_cruise']
    angle = (need - low) / slope
    at = lifts(angle)
    drag = loads['dynamic_pressure_pa'] * area * at['CDi']
    limits, bend = loads['envelope'], min(c['bending']['margin_of_safety'] for c in loads['load_cases'])
    facts = [('Area and span', f'{area:.4g} m2, {2 * half:.4g} m'), ('Lift coefficient in level flight', f'{need:.3f}, with the middle at {angle:.2f} degrees'), ('Drag that its lift costs', f'{drag:.4g} N'), ('Spreads its lift', f'{at["span_efficiency_e"]:.1%} as well as the best wing of this span'),
             ('Greatest lift coefficient along it', f'{max(at["Cl_local"]):.3f}'), ('Slowest in level flight', f'{limits["v_stall_ms"]:.4g} m/s'), ('Has to stand', f'{limits["n_limit_pos"]:.2f} and {limits["n_limit_neg"]:.2f} times its weight, and half as much again before it breaks'), ('Greatest bending moment at its root', f'{abs(loads["root_bending_moment_nm"]) / 1000:.4g} kNm')]
    checks = [{'name': 'Can hold its weight at this speed and height', 'passed': 0 < need <= d.most_lift, 'says': f'lift coefficient {need:.3f}, {d.most_lift:g} at the most'}]
    for c in loads['load_cases']:
        way = 'up' if c['load_factor'] > 0 else 'down'
        for part, name in (('bending', f'The spar stands the greatest pull {way}'), ('shear', f'Its webs stand the greatest pull {way}')):
            r = c[part]
            checks.append({'name': name, 'passed': r['passed'], 'says': f'{r["stress_magnitude_pa"] / 1e6:.4g} MPa, limit {r["allowable_pa"] / 1e6:g}'})
    spec = {'name': 'wing', 'ref_area': area, 'ref_span': 2 * half, 'ref_chord': area / (2 * half), 'mach': min(0.9, d.speed_ms / air['speed_of_sound_ms']), 'sections': [{'le_x': r.x_m, 'le_y': r.y_m, 'le_z': r.z_m, 'chord': r.chord_m, 'incidence_deg': r.twist_deg - d.zero_lift_deg} for r in _few(ribs)]}
    other = None
    try:  # its sections have no camber of their own, so the angle of no lift goes into how they are set
        other = vortices.run_avl_analysis(spec, alpha_deg=angle, velocity_ms=d.speed_ms, density_kgm3=air['density_kgm3'], avl_bin=avl)
        facts.append(('AVL, for comparison', f'lift coefficient {other["CL_3D"]:.3f} at the same angle, {other["span_efficiency_e"]:.1%} as well spread'))
    except vortices.AvlNotFoundError:
        if avl:
            raise DesignError(f'There is no AVL at {avl}') from None
    except vortices.AvlRunError as exc:
        if avl:
            raise DesignError(str(exc)) from None
        facts.append(('AVL, for comparison', 'stopped without an answer'))
    return Report('Wing and its spar', facts, checks, f'For sizing, and no proof that a wing is safe. The lifting line knows no sweep, no height and no drag of the skin{"" if other else ". AVL, which does know sweep, is not installed"}. The spar is two caps and its webs: buckling, joints, twisting and fatigue were not looked at. The lift is taken as spread like an ellipse.',
                  data={'loads': loads, 'lifting_line': {**at, 'root_angle_deg': angle, 'lift_per_rad': math.degrees(slope)}, **({'avl': {k: v for k, v in other.items() if k != 'forces_path'}} if other else {}), 'reserve_in_bending': bend})


BODY = {'kind': 'body', 'stations': [{'x': 0, 'width': 0, 'top': 14, 'bottom': 14, 'wide': 14}, {'x': 40, 'width': 35, 'top': 21, 'bottom': 7, 'wide': 14}, {'x': 120, 'width': 30, 'top': 36, 'bottom': 10, 'wide': 20}, {'x': 185, 'width': 42, 'top': 51, 'bottom': 5, 'wide': 28}, {'x': 255, 'width': 30, 'top': 51, 'bottom': 21, 'wide': 36}],
        'round_nose': True, 'round_tail': False, 'speed_ms': 20.0, 'most_drag_n': 0.25}
FOIL = {'kind': 'airfoil', 'naca': '2412', 'reynolds': 1e6, 'from_deg': -4.0, 'to_deg': 16.0, 'step_deg': 0.5, 'least_lift': 1.3}
WING = {'kind': 'wing', 'ribs': [{'y_m': 0.0, 'chord_m': 1.7881}, {'y_m': 5.3642, 'x_m': 0.15, 'chord_m': 0.8941, 'twist_deg': -2.0}], 'thickness_to_chord': 0.12, 'lift_per_rad': 6.1, 'zero_lift_deg': -2.1, 'most_lift': 1.5, 'mass_kg': 1200.0, 'speed_ms': 60.0, 'altitude_m': 3000.0, 'category': 'normal',
        'spar': {'cap_area_m2': 0.0009, 'web_thickness_m': 0.0008, 'webs': 2, 'material': 'AL2024-T3'}}

BENCHES = [
    Bench('body', 'Smooth body', 'How much air drags on a smooth body near a moving track and presses it down, such as the shell of a model car.', body, _is('body'), example=BODY),
    Bench('airfoil', 'Aerofoil', 'How much an aerofoil lifts and drags at every angle, and where the air lets go of it, with XFOIL.', airfoil, _is('airfoil'), example=FOIL, options=(('--xfoil', {'metavar': 'PROGRAM', 'help': 'where XFOIL is, if not on the PATH'}),)),
    Bench('wing', 'Wing', 'Whether a wing holds its weight, what that costs, and whether its spar stands the strongest gust and turn.', wing, _is('wing'), example=WING, options=(('--avl', {'metavar': 'PROGRAM', 'help': 'where AVL is, if not on the PATH'}),)),
]
