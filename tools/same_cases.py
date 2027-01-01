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
