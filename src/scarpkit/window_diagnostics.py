"""Diagnostic previews only. No scoring or choice of fitting windows."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product

import numpy as np

from .expansion import WindowComparison, _evaluate
from .morphometry import _profile_array


@dataclass(frozen=True)
class EdgeProbe:
    surface: str
    edge: str
    change: int
    comparison: WindowComparison | None
    reason: str = ""


@dataclass(frozen=True)
class PeakReview:
    """Absolute-gradient maxima on the original face in the input coordinates."""

    locations: tuple[float, ...]
    outside: tuple[float, ...]


def _face(parameters):
    left, right = sorted((parameters["upper_range"], parameters["lower_range"]))
    return left[1], right[0]


def peak_review(distance, elevation, original_parameters, trial_parameters):
    """Report original peak positions lost, not a change in the peak's magnitude.

    The inclusive face and tie tolerance match the raw gradient in measure_scarp.
    Scaled slopes and face fits are independent. A flat face has no distinct peak.
    """
    x, z = _profile_array(distance), _profile_array(elevation)
    a, b = _face(original_parameters)
    face = (x >= a) & (x <= b)
    if (x.ndim != 1 or x.shape != z.shape or np.count_nonzero(face) < 3
            or not np.isfinite(z[face]).all() or not np.all(np.diff(x) > 0)):
        raise ValueError("Cannot locate the original slope maximum.")
    pos, heights = x[face], z[face]
    reverse = original_parameters["upper_range"][0] > original_parameters["lower_range"][0]
    if reverse:
        gradient = np.abs(np.gradient(heights[::-1], -pos[::-1]))[::-1]
    else:
        gradient = np.abs(np.gradient(heights, pos))
    maximum = gradient.max()
    if not np.isfinite(maximum):
        raise ValueError("Cannot locate the original slope maximum.")
    if maximum <= 1e-12:
        return PeakReview((), ())
    peaks = pos[np.isclose(gradient, maximum, rtol=1e-10, atol=1e-12)]
    lo, hi = _face(trial_parameters)
    return PeakReview(tuple(peaks.tolist()), tuple(peaks[(peaks < lo) | (peaks > hi)].tolist()))


def _move(x, z, bounds, center, edge, change, nominal):
    lo, hi = bounds
    if hi > center and lo < center:
        raise ValueError("Each original window must stay on its side of C.")
    first, last = x.searchsorted(lo), x.searchsorted(hi, side="right") - 1
    if last - first < 2:
        raise ValueError("Se requieren al menos 3 puntos en cada segmento de superficie.")
    at_high_x = (hi <= center) == (edge == "inner")
    index = last if at_high_x else first
    target = index + (change if at_high_x else -change)
    if target < 0 or target >= len(x):
        raise ValueError("No adjacent sample at this end of the profile.")
    # Removing the outermost sample can trim an existing jump. All other
    # movements expose new terrain to either a surface or the face.
    crosses = change > 0 or edge == "inner"
    if ((crosses and abs(x[target] - x[index]) > 1.5 * nominal)
            or not np.isfinite(z[[index, target]]).all()):
        raise ValueError("A window crosses missing elevations or a sampling gap.")
    new = (lo, float(x[target])) if at_high_x else (float(x[target]), hi)
    if (hi <= center and new[1] > center) or (lo >= center and new[0] < center):
        raise ValueError("Reduce the inward extension to keep C between the windows.")
    return new


def edge_sensitivity(distance, elevation, original, parameters, *, pixel_size=None, complete=None):
    """Yield eight independent comparisons, each against the original measurement.

    A change of +1 adds the nearest sample and -1 removes the boundary sample.
    Invalid moves carry a reason instead of a numeric zero. The trial always uses
    the original resolved center, method, fit options and uncertainty settings.
    """
    x, z = _profile_array(distance), _profile_array(elevation)
    c = float(original.scarp_center)
    if (x.ndim != 1 or x.size < 2 or x.shape != z.shape or not np.isfinite(x).all()
            or not np.all(np.diff(x) > 0) or not np.isfinite(c)):
        raise ValueError("The profile needs a finite increasing axis and a valid center.")
    if parameters.get("scarp_center") not in (None, c) or parameters.get("method", "robust") != original.method:
        raise ValueError("The measurement changed. Reopen the comparison.")
    ranges = np.asarray([parameters["upper_range"], parameters["lower_range"]], float)
    if ranges.shape != (2, 2) or not np.isfinite(ranges).all() or (ranges[:, 0] >= ranges[:, 1]).any():
        raise ValueError("Invalid fitting window.")
    nominal = float(np.median(np.diff(x)))
    for surface, edge, change in product(("upper", "lower"), ("inner", "outer"), (1, -1)):
        i = int(surface == "lower")
        pair = [tuple(r) for r in ranges.tolist()]
        try:
            pair[i] = _move(x, z, pair[i], c, edge, change, nominal)
            result = _evaluate(x, z, original, parameters, c, *pair,
                               int(i == 0 and change == 1), int(i == 1 and change == 1),
                               pixel_size, complete)
        except (ValueError, TypeError, ArithmeticError, np.linalg.LinAlgError) as exc:
            yield EdgeProbe(surface, edge, change, None, str(exc))
        else:
            reason = "" if result.ordered else "Check surface order at C in both fits before saving."
            yield EdgeProbe(surface, edge, change, result, reason)
