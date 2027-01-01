"""What ``same_numbers.py`` runs on both sides. A case gets ``get``, which gives it a module by the name that Mirum has for it."""
from __future__ import annotations

from itertools import product
from pathlib import Path

CASES = {}


def case(name: str):
    def keep(function):
        CASES[name] = function
        return function
    return keep


# ------------------------------------------------------------------ beams, plates and bars

@case('beams:beams on both of their clamps')
def beams(get):
    s = get('vendor.mirum_kernel.structural')
    out = []
    for span, wide, deep, push, clamp in product((0.3, 1.7), (0.01, 0.03), (0.008, 0.021), (3.0, 410.0), (s.ROOT, s.INBOARD)):
        if span * (1 if clamp == s.ROOT else 0.75) >= 10 * deep and span >= 10 * wide:
            out.append(s.analyze(s.prepare(s.Case(span, wide, deep, 69e9, push, s.TIP, clamp, 'SI'))))
    return out


@case('beams:plates, clamped and resting')
def plates(get):
    fea, known = get('engineering.plate_fea'), get('engineering.plate_reference')
    out = []
    for a, edge in product((400.0, 620.0, 1500.0), ('simply_supported', 'clamped')):
        out.append(fea.solve_levels(length_a_mm=a, width_b_mm=400.0, thickness_mm=5.0, pressure_mpa=0.013, youngs_modulus_mpa=71000.0, poissons_ratio=0.33, edge_condition=edge))
        out.append(known.fd_plate(a, 400.0, 5.0, 0.013, 71000.0, 0.33, edge))
    out.append(known.navier_ss(620.0, 400.0, 5.0, 0.013, 71000.0, 0.33))
    return out


@case('beams:bars that are heated at one end')
def bars(get):
    t = get('vendor.mirum_kernel.thermal')
    return [t.run(t.Case(long, 0.01, 0.02, 167.0, watts, 300.0, 'bar.cold_end', 'bar.hot_end', 'bar.sides', 2.36e-5, 293.15, t.FREE, 4e-4, 1e-4, t.FIELD_REF)) for long, watts in product((0.05, 0.2), (0.7, 30.0))]


# ------------------------------------------------------------------ circuits

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def _circuit(get, file: str, analyses: list, **how):
    engine, project = get('mirum_terminal.circuits.engine'), get('mirum_terminal.circuits.project')
    ran, circuit = engine.Engine(engine.find()), project.find(EXAMPLES / 'circuits' / file)
    return [circuit.ask(ran, [a], **how)['results'] for a in analyses]


@case('circuits:the amplifier that KiCad drew')
def amplifier(get):
    return _circuit(get, 'amplifier', ['.op', '.tran 5u 10m', '.ac dec 20 10 10meg', '.dc V2 0 20 0.1'], measure=True)


@case('circuits:the counter with digital parts')
def counter(get):
    return _circuit(get, 'counter.cir', ['.tran 50n 100u'])


# ------------------------------------------------------------------ engines

NUMBERS = dict(bore=.092, stroke=.080, rod_ratio=1.8, ratio=10.0, speed=21.0, valve_share=.74, valve_split=.55, lift_in=.31, lift_ex=.33, open_in=250, open_ex=250, mid_in=108, mid_ex=112, length_in=.15, pipe_in=.95, length_ex=.35, pipe_ex=1.0, flare=1.15, phi=1.12, pressure=2.2)


def _proved(get, data: dict, **ask):
    """Everything that a finished engine is asked, with every number behind it."""
    engine, prove = get('engines.engine'), get('engines.prove')
    v, q, turbo, fuel = engine.read(data)
    return prove.prove(v, q, turbo, engine.Brief(fuel=data['fuel'], goal='all', **ask), fuel)


def _middling(get, layout: dict, turbo: bool, fuel: str) -> dict:
    """An engine whose open numbers all lie a little under the middle of what they may be."""
    import numpy as np
    engine, q = get('engines.engine'), get('engines.layout').Layout(**layout)
    brief = engine.Brief(power=1.0, most=9e9, fuel=fuel)
    return engine.record(engine.decode(np.full((1, len(engine.OPEN[q.kind])), 0.45), q, brief, turbo), 0, q, turbo, brief, ('petrol', 'e85').index(fuel))


@case('engines:the star of 12 that Mirum grew')
def star(get):
    import json
    return _proved(get, json.loads((EXAMPLES / 'engines/evolved/engine.json').read_text(encoding='utf-8')))


@case('engines:a turbocharged twin')
def twin(get):
    return _proved(get, {'layout': {'spokes': 2, 'rows': 1, 'shafts': 1, 'gap': 90, 'kind': 'crank'}, 'turbo': True, 'fuel': 'petrol', 'grade': 'supercar', 'numbers': NUMBERS})


@case('engines:a racing V8 without a turbocharger, on E85')
def v8(get):
    return _proved(get, _middling(get, {'spokes': 2, 'rows': 4, 'gap': 90}, False, 'e85'), duty='race')


@case('engines:three cylinders with opposed pistons')
def opposed(get):
    return _proved(get, _middling(get, {'spokes': 1, 'rows': 3, 'shafts': 2, 'kind': 'opposed'}, True, 'petrol'))


@case('engines:a real one, Honda, beside what is published')
def honda(get):
    published = get('engines.published')
    return published.compare(published.ENGINES[0], rounds=3, many=12, pipes=None)


# ------------------------------------------------------------------ air

def _ellipsoid(law, long: float, wide: float, high: float):
    import numpy as np
    half = [wide / 2 * max(0.0, 1 - (2 * x / long - 1) ** 2) ** 0.5 for x in np.linspace(0, long, 13)]
    return law.Body([law.Station(float(x), 2 * r, high + r, high - r, high) if 0 < k < 12 else law.Station(float(x), 0, high, high, high) for k, (x, r) in enumerate(zip(np.linspace(0, long, 13), half))], round_tail=True)


@case('air:smooth bodies near a track and far from it')
def bodies(get):
    law, panels = get('smooth.law'), get('smooth.panels')
    at = law.Station
    made = [law.Body([at(0, 0, 14, 14, 14), at(40, 35, 21, 7, 14), at(120, 30, 36, 10, 20), at(185, 42, 51, 5, 28), at(255, 30, 51, 21, 36)]),
            law.Body([at(0, 0, 20, 20, 20), at(15, 21, 16.25, 5.25, 10.75), at(30, 8, 15, 2, 8.5)]), _ellipsoid(law, 300, 50, 28), _ellipsoid(law, 100, 100, 5000)]
    return [[b.volume(), b.tightest_bend(), *(vars(a) for a in panels.airs(b, (None, 2.0), speed=speed))] for b in made for speed in (11.0, 24.0)]


@case('air:wings by the lifting line')
def wings(get):
    import math
    line = get('analysis.lifting_line')
    at = [abs(math.cos(math.pi * k / 30)) for k in range(1, 30)]
    return [line.prandtl_lifting_line([1.4 * (1 - (1 - taper) * f) for f in at], [twist * f for f in at], 6.0, -2.1, 9.0, angle, 40.0, 1.1, 29) for taper, twist, angle in product((1.0, 0.5, 0.2), (0.0, -3.0), (1.0, 8.0))]


@case('air:flight loads and spars')
def spars(get):
    s = get('analysis.structures')
    box = {'chord_root_m': 1.79, 'thickness_to_chord': 0.12, 'cap_area_m2': 9e-4, 'spar_web_thickness_m': 8e-4, 'n_spars': 2}
    return [s.analyze_wing_structure({'mtow_kg': kg, 'cruise_alt_m': high, 'cruise_speed_ms': fast, 'category': kind}, {'area_m2': 14.4, 'span_m': 10.7}, box, material=metal)
            for kg, high, fast, kind, metal in product((700.0, 1900.0), (0.0, 3000.0, 12500.0), (45.0, 110.0), ('normal', 'acrobatic'), ('AL2024-T3', 'TI-6AL-4V'))]


# ------------------------------------------------------------------ cars

def _plain_car() -> dict:
    import json
    return json.loads((EXAMPLES / 'cars/plain/car.json').read_text(encoding='utf-8'))


@case('cars:the plain example, with everything it is asked')
def plain_car(get):
    proof = get('cars.prove').prove(_plain_car())
    car = proof.pop('car')
    return [{k: v for k, v in proof.items() if k != 'solved'}, [vars(p) for p in car.parts], car.at, car.wiring['rows']]


@case('cars:other places, seats, tyres and a hybrid with open pipes')
def other_cars(get):
    car, judge = get('cars.car'), get('cars.judge')
    data = _plain_car()
    out = []
    for more in ({'place': 'front', 'seats': 'side', 'fan': False}, {'place': 'rear', 'seats': 'line', 'tyres': 'slick'}, {'place': 'both', 'drive': 'all', 'carbon': True}, {'place': 'pair', 'seats': 'side'}, {'hybrid': True, 'motors': 'both', 'pack': 'knees', 'straight': True}):
        built = car.read({**data, 'plan': {**data['plan'], **more}})
        out.append([built.mass, judge.judge(built)])
    return out


@case('cars:real cars beside what is published')
def real_cars(get):
    published = get('cars.published')
    return [published.compare(real) for real in published.CARS]


# ------------------------------------------------------------------ CO2 cars

@case('co2:the cars that Mirum found, and each with wider wheels')
def co2_cars(get):
    from dataclasses import replace
    known, standing = get('dragsters.race.cars'), get('dragsters.race.score').standing
    score, spread = get('dragsters.race.score'), get('dragsters.race.spread')
    out = []
    for season in known.SEASONS:
        plain = known.load(season)
        for car in (plain, replace(plain, rear=replace(plain.rear, width=plain.rear.width + 2))):
            found = score.score(car, solved=known.solved(car))
            run = score.as_runner(car, found['aero'])
            out.append([found, standing(car), car.judge(), spread.races(run, rough=found['rough']['drag_area'], calm=found['calm']['drag_area'], days=60)])
    return out


# ------------------------------------------------------------------ gliders

def _gliders(get):
    spec = get('gliders.design_spec')
    return [spec.preset(get('gliders.spec').GliderRequest(ranges={'wing': {'style': [wing]}, 'fuselage': {'style': [body]}, 'tail': {'kind': [tail]}}))
            for wing, body, tail in (('tapered', 'pod_boom', 'conventional'), ('elliptical', 'torpedo', 'T'), ('polyhedral', 'slab', 'V'), ('polyhedral', 'pod_boom', 'conventional'))]


@case('gliders:balance, trim, glide and how they right themselves')
def gliders(get):
    out = []
    for spec in _gliders(get):
        glider = spec.build()
        found = get('gliders.search').admissible(glider, spec.request, get('gliders.model.analysis').evaluate(glider))
        out.append([found, get('gliders.design_spec').placement(glider), glider.mass_summary()])
    return out


@case('gliders:forces at a given speed and angle')
def glider_forces(get):
    spec = get('gliders.design_spec')
    out = []
    for glider, (speed, up, sideways, high) in product(_gliders(get), ((5, 4, 0, 0), (7, -3, 5, 1500), (12, 9, -8, 5000))):
        glider.flight_conditions = spec.FlightConditions(mode='specified', airspeed_m_s=speed, alpha_deg=up, beta_deg=sideways, altitude_m=high)
        out.append(get('gliders.flight_conditions').evaluate_conditions(glider.build(), glider))
    return out


# ------------------------------------------------------------------ aircraft

def _mission_glider(get, process='sheet_foam', **more):
    """A glider for a mission, as the tests of both have it."""
    part = lambda name: get(f'cem.glider.{name}')  # noqa: E731
    req = part('requirements').GliderMissionRequirements.model_validate({'launch': {'method': 'drop'}, 'process': process, 'reference_target': 1200.0, 'constraints': {'payload': {'mass_kg': 0.06, 'diameter_m': 0.045, 'length_m': 0.06}}, **more})
    calibration = part('calibration').initial()
    request, cfg = part('model').configuration(req, calibration, process)
    glider = get('gliders.design_spec').preset(request).build()
    glider.cfg = cfg
    glider.wing.root_chord, glider.wing.taper, glider.wing.span = 0.18, 0.75, 1.25
    glider.tail.h_root_chord, glider.tail.h_span, glider.tail.v_root_chord, glider.tail.v_height, glider.tail.v_taper = 0.10, 0.30, 0.11, 0.12, 0.9
    return req, request, calibration, part('model').as_sized(glider)


@case('aircraft:gliders for a mission, by drop, throw and catapult, in wind and lift')
def missions(get):
    out = []
    for process, more in (('sheet_foam', {}), ('balsa', {'launch': {'method': 'catapult'}}), ('fdm_lwpla', {'launch': {'method': 'hand_toss'}, 'environment': {'kind': 'wind', 'wind_m_s': 3.0}}), ('sheet_foam', {'objective': 'duration_s', 'environment': {'kind': 'uniform_uplift', 'uplift_m_s': 0.2}})):
        req, request, calibration, glider = _mission_glider(get, process, **more)
        found = get('cem.glider.model').evaluate_candidate(glider, request, req, calibration, process)
        out.append([found, get('cem.glider.feasibility').feasibility(req, calibration)])
        if found['valid']:
            out.append(get('cem.glider.uncertainty').uncertainty(req, found, calibration, process, get('cem.glider.physics').launch_state(req.launch, calibration)))
    return out


@case('aircraft:a glider of foam, rods and sleeves, built, measured and flown again')
def built_glider(get):
    import tempfile
    from dataclasses import asdict
    from pathlib import Path
    req, request, calibration, glider = _mission_glider(get, construction='segmented_foam_wing_v1')
    found = get('cem.glider.model').evaluate_candidate(glider, request, req, calibration, 'sheet_foam')
    same = {'process': 'sheet_foam', 'parameters': {'wing': asdict(glider.wing), 'fuselage': asdict(glider.fuse), 'tail': asdict(glider.tail)}, 'placement': get('gliders.design_spec').placement(glider)}
    elite = get('gliders.search').finite_json({'elite_id': get('cem.core').digest(same)[:16], 'result': found, **same})
    with tempfile.TemporaryDirectory() as folder:
        report = get('cem.glider.service').build_design(req, calibration, elite, Path(folder))
    closure = report['closure']
    parts = [{k: v for k, v in p.items() if k != 'sha256'} for p in closure['parts']]
    return [report['status'], report['uncertainty'], report['closure_attempts'], parts, {k: closure[k] for k in ('measured_mass_kg', 'mass_relative_error', 'measured_spar_stress_pa', 'measured_spar_root_inertia_m4', 'spar_structure', 'reanalysis', 'delivered_bounds_m')}]


@case('aircraft:layouts without a usual tail, their balance, controls and inertia')
def layouts(get):
    families = get('cem.glider.families')
    out = []
    for family, place in (('tailless_swept', 0.22), ('canard', 0.30), ('tandem', 0.10)):
        parameters = families.BUILDERS[family].Parameters().model_dump(mode='json')
        parameters['inventory']['equipment_x_m'] = place
        craft = families.build(family, parameters)
        found = get('cem.glider.families.diagnostics').diagnose(families.archive(craft))
        moved = get('cem.glider.families.control_response').sweep(families.archive(craft), {'coarse_resolution': 2, 'fine_resolution': 3})
        weight = get('cem.glider.families.physics.mass').family_screening_properties(craft)
        out.append([found['state'], found['mesh_levels'], found.get('mesh_changes'), moved['mesh_derivative_changes'], [[c['central_derivative_per_rad'] for c in level['channels']] for level in moved['mesh_levels']], weight['cg_m'], weight['inertia_cg_kg_m2']])
    return out


@case('aircraft:steady flight, motions and controls from coefficients, and the Boeing 747')
def pushed(get):
    at = lambda name: get(f'cem.glider.families.physics.{name}')  # noqa: E731
    fixtures, trim, dynamics, mass = (at(n) for n in ('fixtures', 'trim', 'dynamics', 'mass'))
    r = fixtures.published_747()
    size = {'reference_span_m': 59.64, 'reference_chord_m': 8.32}
    held = trim.verify_equilibrium(revision_sha256=r['model'].revision, required=('reference_aero',), model=r['model'], mass=r['mass'], flight_state=r['flight_state'], controls={}, gravity_m_s2=r['g_m_s2'], source='published reference', **size)
    out = [dynamics.linearize(held, model=r['model'], mass=r['mass'], required=('reference_aero',), control_limits=[], unsteady=late, **size) for late in (None, r['unsteady'])]
    limits = [{'name': name, 'limit_deg': 20.0} for name in ('elevator', 'aileron')]
    for slope, sway in product((-0.8, -1.5), (-0.08, -0.02)):
        craft = fixtures.LinearAircraft(Cma=slope, Clb=sway)
        weight = mass.reference_rigid_body(0.5, (0.25, 0.0, 0.0), [[0.0376, 0.0, -0.001], [0.0, 0.0097, 0.0], [-0.001, 0.0, 0.0465]], source='case')
        steady = trim.solve({'revision_sha256': craft.revision, 'required': ['fixture_aero'], 'variables': [{'name': 'speed_m_s', 'lower': 3.0, 'upper': 30.0, 'initial': 8.0}, {'name': 'alpha_deg', 'lower': -5.0, 'upper': 11.0, 'initial': 2.0}, {'name': 'pitch_deg', 'lower': -30.0, 'upper': 30.0, 'initial': -2.0}], 'equations': ['Fz', 'Fx', 'My'],
                             'fixed': {'beta_deg': 0.0, 'bank_deg': 0.0, 'control:elevator': 0.0, 'control:aileron': 0.0}, 'controls': [{**c, 'reserve_deg': 5.0} for c in limits], 'reference_chord_m': craft.chord_m, 'reference_span_m': craft.span_m}, craft, weight)
        moves = dynamics.linearize(steady, model=craft, mass=weight, required=('fixture_aero',), control_limits=limits, reference_span_m=craft.span_m, reference_chord_m=craft.chord_m)
        out.append([steady, moves, at('stability').assess(moves, at('stability').mission_limits_requirement())])
    return out


@case('aircraft:wing structure of foam with rods, loads and glue')
def mounted(get):
    import tempfile
    from pathlib import Path
    wing = get('cem.glider.shapes').ShapedWing(id='mounted-fixture', style='polyhedral', span=1.0, root_chord=0.14, taper=0.8, dihedral_deg=0.0, sweep_qc_deg=0.0, incidence_deg=0.0, washout_deg=0.0, naca='0012', chord_factors=(1.0, 0.9, 1.1, 0.95, 1.0))
    with tempfile.TemporaryDirectory() as folder:
        return get('cem.glider.mounted_wing').size_fixture(wing, Path(folder) / 'x', non_wing_mass_kg=0.05, load_factor=2.0, peak_torque_nm_m=0.01)
