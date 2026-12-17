"""Read-only window sensitivity check. Never updates a stored measurement."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .morphometry import SurfaceFit, SurfaceSplit, _profile_array, _review_surface, measure_scarp


@dataclass(frozen=True)
class Projection:
    window: tuple[float, float]
    fit: SurfaceFit
    extrapolation: float
    split: SurfaceSplit


@dataclass(frozen=True)
class ExtrapolationReview:
    status: str
    center: float
    nominal: float
    upper: Projection
    lower: Projection
    original_ordered: bool
    side: str | None = None
    extension: Projection | None = None
    contrast: float | None = None
    ordered: bool | None = None
    tolerance: float | None = None

    @property
    def delta(self):
        if not self.ordered or not self.original_ordered:
            return None
        return self.contrast - self.nominal


def review_extrapolation(distance, elevation, upper_range, lower_range, scarp_center,
                         *, method="robust", surface_tolerance=None):
    """Compare Vs at one fixed center, never selecting a window by its outcome.

    Only the shorter, under-sampled window is extended towards the center.
    An absent contrast is not a zero difference. The caller must assess whether
    the extension belongs to the same geomorphic surface. All units are linear.
    """
    x, z = _profile_array(distance), _profile_array(elevation)
    windows = (tuple(upper_range), tuple(lower_range))
    original = measure_scarp(x, z, *windows, scarp_center, method=method,
                             surface_tolerance=surface_tolerance, assess_stability=False)
    center = original.scarp_center

    def projection(window, fit):
        # Report spans even without a study tolerance. Never imply a pass in that case.
        split = _review_surface(x, z, window, fit, center, surface_tolerance or np.inf)
        if surface_tolerance is None and split.projection_span is not None:
            split = replace(split, status="unrated")
        return Projection(window, fit, max(fit.x_min - center, center - fit.x_max, 0.), split)

    def ordered(result):
        return bool(result.upper_fit.elevation_at(center) > result.lower_fit.elevation_at(center))

    def result(status, side=None, extension=None, trial=None):
        return ExtrapolationReview(
            status, center, original.vertical_separation,
            projection(windows[0], original.upper_fit), projection(windows[1], original.lower_fit),
            ordered(original), side, extension, trial.vertical_separation if trial else None,
            ordered(trial) if trial else None, surface_tolerance,
        )

    spans = [x[(x >= a) & (x <= b) & np.isfinite(z)] for a, b in windows]
    i = int(len(spans[1]) < len(spans[0]))
    short, other = spans[i], spans[1-i]
    if not (5 <= len(short) < 10 <= len(other)):
        return result("count")
    side = ("upper", "lower")[i]
    eps = min(0.01 * np.min(np.diff(x)), max(1e-9, 8 * np.spacing(np.max(np.abs(x)))))
    if abs(np.mean(short - center)) <= np.ptp(short) + eps:
        return result("distance", side)

    # Measure from the outermost sample, independent of digitising direction.
    direction = 1 if short.mean() < center else -1
    origin = short[0] if direction == 1 else short[-1]
    offset = direction * (x - origin)
    width = np.ptp(other)
    limit = 0.5 * (np.ptp(short) + direction * (center - origin))
    if width > limit + eps:
        return result("space", side)
    idx = np.flatnonzero((offset >= 0) & (offset <= width + eps))[::direction]
    if len(idx) < 10 or offset[idx[-1]] < width - eps:
        return result("sampling", side)
    if not np.all(np.isfinite(z[idx])) or np.max(np.diff(offset[idx])) > 1.5 * np.median(np.diff(x)):
        return result("gap", side)
    proposal = list(windows)
    a, b = windows[i]
    proposal[i] = (min(a, x[idx].min()), max(b, x[idx].max()))
    try:
        trial = measure_scarp(x, z, *proposal, center, method=method, assess_stability=False)
    except ValueError:
        return result("invalid", side)
    fit = (trial.upper_fit, trial.lower_fit)[i]
    return result("trial", side, projection(proposal[i], fit), trial)
