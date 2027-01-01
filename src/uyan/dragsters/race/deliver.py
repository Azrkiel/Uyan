"""Everything that is known of one car, as plain numbers and as a scorecard."""
from __future__ import annotations

from . import cars, spread
from .car import CarSpec
from .rules import GUIDE, SEASONS
from .score import as_runner, score

def card(car: CarSpec, *, beat: float | None = None) -> dict:
    """Everything the score says of a car, as plain numbers."""
    found = score(car, solved=cars.solved(car))
    runner, weight, run = as_runner(car, found['aero']), found['weight'], found['run']
    times = spread.races(runner, rough=found['rough']['drag_area'], calm=found['calm']['drag_area'])
    total = weight['mass_g'] + 28.5
    cg = (weight['mass_g'] * weight['x'] + 28.5 * runner.cartridge_x) / total
    rear = (cg - car.front_axle_x) / runner.wheelbase
    season = SEASONS[car.season]
    return {'season': car.season, 'rules_from': GUIDE, 'unsure': season.unsure, 'time_s': found['time_s'], 'spread': spread.summary(times, beat), 'mass_g': weight['mass_g'],
            'density_g_cm3': car.density, 'material': car.material, 'rolling_mass_g': weight['rolling_mass_g'], 'parts': weight['parts'], 'drag_area_mm2': found['aero']['drag_area'],
            'drag_n_at_20': found['aero']['drag_area'] * 1e-6 * 0.602 * 400, 'lift_n_at_20': found['aero']['lift_area'] * 1e-6 * 0.602 * 400, 'drag_parts': found['rough']['parts'], 'air_from': '3D flow solution (OpenFOAM)' if found['solved'] else 'quick estimate',
            'rear_share_at_rest': rear, 'balance_point_mm': [weight['x'], weight['z']], 'least_front_n': run['least_front_n'], 'least_rear_n': run['least_rear_n'],
            'top_speed_m_s': run['top_speed_m_s'], 'top_acceleration_m_s2': run['top_acceleration_m_s2'], 'history': run['history'][::25]}


def text(r: dict) -> str:
    s = r['spread']
    lines = [f'# Scorecard, TSA {r["season"]}', '', f'Rules: {r["rules_from"]}. {r["unsure"]}'.strip(), '', '| | |', '|---|---|',
             f'| Predicted time over 20 m | {r["time_s"]:.3f} s, likely between {s["low_s"]:.3f} and {s["high_s"]:.3f} s |']
    if 'beat_s' in s:
        lines.append(f'| Against {s["beat_s"]:.3f} s | faster in {s["races_won"]:.1%} of simulated races; all of 10 races in {s["all_won"]:.1%} of simulated days |')
    lines += [f'| Mass without cartridge | {r["mass_g"]:.1f} g |', f'| Extra mass from turning wheels | {r["rolling_mass_g"]:.1f} g |',
              f'| Drag at 20 m/s | {r["drag_n_at_20"]:.3f} N ({r["drag_area_mm2"]:.0f} mm2 of drag area) |', f'| Lift at 20 m/s | {r["lift_n_at_20"]:+.3f} N |',
              f'| Weight on the rear axle, standing | {r["rear_share_at_rest"]:.0%} |', f'| Least load on the front / rear axle in the race | {r["least_front_n"]:.2f} / {r["least_rear_n"]:.2f} N |',
              f'| Top speed | {r["top_speed_m_s"]:.1f} m/s |', '', '## Rules', '', '| Rule | This car | Least | Most | Room |', '|---|---|---|---|---|']
    lines += [f'| {q["says"]} | {q["value"]} {q["unit"]} | {"" if q["low"] is None else q["low"]} | {"" if q["high"] is None else q["high"]} | {q["room"]} |' for q in r.get('rules', ())]
    lines += ['', '## Where the drag comes from', '', f'From: {r["air_from"]}.', '', '| | mm2 |', '|---|---|', *[f'| {k.capitalize()} | {v:.0f} |' for k, v in r['drag_parts'].items()],
              '', '## What it weighs', '', '| Part | g | from the nose, mm | above the track, mm |', '|---|---|---|---|', *[f'| {p["part"].capitalize()} | {p["mass_g"]:.2f} | {p["x"]:.0f} | {p["z"]:.1f} |' for p in r['parts']],
              '', 'The time is a prediction. The cartridge, the track and the finish of a real car decide the last hundredths, and only a race shows them.', '']
    return '\n'.join(lines)
