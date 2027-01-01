"""What a design has to keep to, beside the limits of ``model.analysis``."""
import math

ASSUMPTIONS = ('Small passive fixed-surface glider; still air; sea-level standard atmosphere; '
               'steady trimmed glide from the stated launch height. Distance = height × L/D. '
               'AeroSandbox/NeuralFoil screening predictions, not flight validation. '
               'Mass uses supplied areal densities. Structural strength, launch loads, gusts, '
               'wing flex and landing transients are not evaluated. ')


def finite_json(value):
    if isinstance(value, dict):
        return {k: finite_json(v) for k, v in value.items() if k != 'traceback'}
    if isinstance(value, (list, tuple)):
        return [finite_json(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def admissible(glider, spec, result):
    """Enforce user caps and fail closed on nonfinite objective/constraint evidence."""
    reasons = [s for s in result.get('fail_reasons', '').split('; ') if s]
    if result.get('valid'):
        required = ('L_over_D', 'mass_kg', 'glide_speed_m_s', 'static_margin',
                    'CL_trim', 'CLmax_est', 'Cm_trim', 'Cma', 'Clb', 'Cnb',
                    'dutch_roll_zeta', 'dutch_roll_real', 'roll_real', 'spiral_real')
        if any(not isinstance(result.get(k), (int, float)) or not math.isfinite(result[k]) for k in required):
            reasons.append('nonfinite or missing analysis evidence')
        elif (result['L_over_D'] <= 0 or result['mass_kg'] <= 0
              or result['mass_kg'] > spec.max_total_mass_kg
              or not 0 < result['glide_speed_m_s'] <= spec.max_flight_speed_m_s
              or result['static_margin'] < spec.static_margin_min
              or result['CL_trim'] > spec.stall_margin * result['CLmax_est']):
            reasons.append('designer constraint violated')
        # Measure the full export envelope, including tail and swept/twisted surfaces.
        import numpy as np
        points, _ = glider.airplane().mesh_body(method='tri')
        bounds = np.ptp(points, axis=0)
        if not np.isfinite(bounds).all():
            reasons.append('nonfinite geometry envelope')
        elif bounds[0] > spec.max_length_m + 1e-9 or bounds[1] > spec.max_wingspan_m + 1e-9:
            reasons.append('assembled geometry exceeds maximum dimensions')
        result['overall_length_m'], result['overall_span_m'] = float(bounds[0]), float(bounds[1])
    result.update(valid=bool(result.get('valid')) and not reasons, fail_reasons='; '.join(reasons))
    return result
