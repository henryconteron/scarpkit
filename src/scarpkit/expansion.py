"""Preview wider fitting windows without changing a profile or its initial picks."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .morphometry import ScarpMetrics, _profile_array, measure_scarp
from .multiscale import ScaleReview, review_window_scales


@dataclass(frozen=True)
class WindowComparison:
    parameters: dict
    expanded: ScarpMetrics
    scales: ScaleReview
    delta: float
    ordered: bool
    added: tuple[int, int]


def _extend(x, z, bounds, center, amounts, nominal):
    lo, hi = bounds
    toward, away = amounts
    if hi <= center:
        a, b = lo - away, hi + toward
    elif lo >= center:
        a, b = lo - toward, hi + away
    else:
        raise ValueError("Each original window must stay on its side of C.")
    # Include samples at an exact edge despite round-off in, for example, 0.3 - 0.1.
    def snap(v):
        i = min(len(x) - 1, x.searchsorted(v))
        j = min((i, max(0, i - 1)), key=lambda k: abs(x[k] - v))
        tol = min(nominal * 1.e-7, 8 * np.spacing(max(1., abs(lo), abs(hi), abs(v))))
        return float(x[j]) if abs(x[j] - v) <= tol else float(v)

    a = min(lo, snap(a)) if a < lo else lo
    b = max(hi, snap(b)) if b > hi else hi
    if lo < x[0] or hi > x[-1] or a < x[0] or b > x[-1]:
        raise ValueError("The requested window extends beyond the profile.")
    if (hi <= center and b > center) or (lo >= center and a < center):
        raise ValueError("Reduce the inward extension to keep C between the windows.")
    old = (x >= lo) & (x <= hi)
    new = (x >= a) & (x <= b)
    added = int(np.count_nonzero(new & ~old))
    if any(amounts) and not added:
        raise ValueError("An extended window adds no samples. Increase the distance or set both values to zero.")
    # Never bridge a void in added terrain. Existing gaps are reported by
    # review_window_scales even when comparing just the opposite flank.
    extra = new & ~old
    adjacent = new[:-1] & new[1:] & (extra[:-1] | extra[1:])
    if not np.isfinite(z[extra]).all() or np.any(np.diff(x)[adjacent] > 1.5 * nominal):
        raise ValueError("A window crosses missing elevations or a sampling gap.")
    return (float(a), float(b)), added


def compare_windows(distance, elevation, original, parameters, *,
                    upper=(0., 0.), lower=(0., 0.), pixel_size=None, complete=None):
    """Extend A and B by (toward C, away from C), in axis units.

    Pass the metrics and parameters from the same measurement. Use the resolved
    center even if the original pick was automatic. Warnings do not change Vs.
    The caller decides whether to keep the alternative.
    """
    x, z = _profile_array(distance), _profile_array(elevation)
    c = float(original.scarp_center)
    if (x.ndim != 1 or x.size < 2 or x.shape != z.shape or not np.isfinite(x).all()
            or not np.all(np.diff(x) > 0) or not np.isfinite(c)):
        raise ValueError("The profile needs a finite increasing axis and a valid center.")
    if parameters.get("scarp_center") not in (None, c) or parameters.get("method", "robust") != original.method:
        raise ValueError("The measurement changed. Reopen the comparison.")
    windows = np.asarray([parameters["upper_range"], parameters["lower_range"]], float)
    if (windows.shape != (2, 2) or not np.isfinite(windows).all()
            or (windows[:, 1] <= windows[:, 0]).any()):
        raise ValueError("Invalid fitting window.")
    ext = np.asarray([upper, lower], float)
    if ext.shape != (2, 2) or not np.isfinite(ext).all() or (ext < 0).any():
        raise ValueError("Use finite, nonnegative extension distances.")
    if not ext.any():
        raise ValueError("Add samples to at least one window.")
    nominal = float(np.median(np.diff(x)))
    (a, na), (b, nb) = [_extend(x, z, bounds, c, amounts, nominal)
                        for bounds, amounts in zip(windows, ext)]
    return _evaluate(x, z, original, parameters, c, a, b, na, nb, pixel_size, complete)


def _evaluate(x, z, original, parameters, c, a, b, na, nb, pixel_size, complete):
    """Use identical geometry, measurement and review for both preview modes."""
    left, right = sorted((a, b))
    if (left[1] >= right[0] or not left[1] <= c <= right[0]
            or np.count_nonzero((x >= left[1]) & (x <= right[0])) < 3):
        raise ValueError("Leave at least three samples between the inner edges, including the edges.")
    trial = dict(parameters, upper_range=a, lower_range=b, scarp_center=c)
    measured = measure_scarp(x, z, **trial)
    review = review_window_scales(
        x, z, a, b, c, method=measured.method, complete=complete, pixel_size=pixel_size,
        window_shift=trial.get("window_shift"),
        stability_tolerance=trial.get("stability_tolerance", 0.20),
    )

    def ordered(metrics):
        u = metrics.upper_fit.elevation_at(c)
        l = metrics.lower_fit.elevation_at(c)
        return bool(u - l > 64 * np.finfo(float).eps * max(abs(u), abs(l), 1.))

    return WindowComparison(
        trial, measured, review, float(measured.vertical_separation - original.vertical_separation),
        ordered(original) and ordered(measured), (na, nb),
    )
