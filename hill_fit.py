"""
Fit Hill equations to ddigitize-exported dose-response traces and compare
recovered parameters with the true generating values.

The JSON must have logX: true in the coordinate_system so that ddigitize
exports xy_values with log-scale x calibration.
"""

import json
import sys
import numpy as np
from scipy.optimize import curve_fit

# Usage: python hill_fit.py [path/to/session.json]
JSON_PATH = sys.argv[1] if len(sys.argv) > 1 else 'dose_response_calibrated.json'

TRUE_PARAMS = {
    'Compound A': dict(ec50=0.010, n=1.5, emax=100.0),
    'Compound B': dict(ec50=0.30,  n=1.2, emax=89.0),
    'Compound C': dict(ec50=2.0,   n=2.0, emax=72.0),
    'Compound D': dict(ec50=100.0, n=1.3, emax=94.0),
}


def hill(x, ec50, n, emax):
    return emax * x**n / (ec50**n + x**n)


def load_traces(json_path):
    with open(json_path) as f:
        d = json.load(f)
    curves = []
    for c in d['curves']:
        xy = c.get('xy_values', {})
        x = np.array(xy.get('x', []))
        y = np.array(xy.get('y', []))
        if len(x) == 0:
            continue
        mask = np.isfinite(x) & np.isfinite(y) & (x > 0)
        curves.append(dict(name=c['name'], color=c.get('color', 'gray'),
                           x=x[mask], y=y[mask]))
    return curves


def fit_hill(x, y):
    try:
        p0 = [x[np.argmin(np.abs(y - np.max(y) / 2))], 1.5, np.max(y)]
        bounds = ([1e-6, 0.3, 20], [1e6, 8, 150])
        popt, pcov = curve_fit(hill, x, y, p0=p0, bounds=bounds,
                               maxfev=20000)
        perr = np.sqrt(np.diag(pcov))
        return dict(ec50=popt[0], n=popt[1], emax=popt[2],
                    ec50_se=perr[0], n_se=perr[1], emax_se=perr[2])
    except Exception as e:
        print(f"  Fit error: {e}")
        return None


def main():
    curves = load_traces(JSON_PATH)
    # Auto-assign: match each curve to the compound with the nearest EC50
    unassigned = list(TRUE_PARAMS.keys())
    assignments = []
    for curve in curves:
        fit_tmp = fit_hill(curve['x'], curve['y'])
        if fit_tmp:
            best = min(unassigned,
                       key=lambda c: abs(np.log10(fit_tmp['ec50'])
                                         - np.log10(TRUE_PARAMS[c]['ec50'])))
        else:
            best = unassigned[0]
        assignments.append(best)
        unassigned.remove(best)

    print(f"{'Compound':<12} {'True EC50':>10} {'Fit EC50':>10} {'Err(log)':>9} "
          f"{'True n':>7} {'Fit n':>7} {'Err n':>7} "
          f"{'True Emax':>10} {'Fit Emax':>10} {'Err Emax':>9}")
    print('─' * 95)

    for curve, cname in zip(curves, assignments):
        true = TRUE_PARAMS[cname]
        fit  = fit_hill(curve['x'], curve['y'])

        if fit:
            ec50_err_log = abs(np.log10(fit['ec50']) - np.log10(true['ec50']))
            n_err        = abs(fit['n']    - true['n'])
            emax_err     = abs(fit['emax'] - true['emax'])
            print(f"{cname:<12} {true['ec50']:>10.4g} {fit['ec50']:>10.4g} "
                  f"{ec50_err_log:>9.4f} "
                  f"{true['n']:>7.2f} {fit['n']:>7.2f} {n_err:>7.2f} "
                  f"{true['emax']:>10.1f} {fit['emax']:>10.1f} {emax_err:>9.1f}")
        else:
            print(f"{cname:<12}  FIT FAILED")


if __name__ == '__main__':
    main()
