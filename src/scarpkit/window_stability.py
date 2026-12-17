"""Read-only, paired one-sample diagnostics for a chosen window comparison."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .morphometry import _coverage_array, _profile_array
from .window_diagnostics import edge_sensitivity, peak_review


@dataclass(frozen=True)
class FitChange:
    side: str
    added: int
    removed: int
    excluded: tuple[float, ...]
    reinstated: tuple[float, ...]


@dataclass(frozen=True)
class Movement:
    delta: float | None
    percent: float | None
    changes: tuple[FitChange, ...]
    reason: str = ""


@dataclass(frozen=True)
class EdgeSeries:
    separation: float
    moves: tuple[Movement, ...]
    warnings: tuple[str, ...]

    @property
    def count(self):
        return sum(m.delta is not None for m in self.moves)

    @property
    def maximum(self):
        """Do not compare partial maxima, even if the same tests failed."""
        if self.count != 8:
            return None
        return max(abs(m.delta) for m in self.moves)

    @property
    def percent(self):
        if self.maximum is None or any(m.percent is None for m in self.moves):
            return None
        return max(abs(m.percent) for m in self.moves)


@dataclass(frozen=True)
class WindowAudit:
    original: EdgeSeries
    alternative: EdgeSeries
    changes: tuple[FitChange, ...]
    face_changed: bool
    peak_lost: bool


def _changes(x, z, m, params, other, options):
    """Match samples by position within each side, never by row number in a fit."""
    result = []
    for side, letter in (("upper", "A"), ("lower", "B")):
        key = side + "_range"
        a, b = params[key]
        u, v = options[key]
        if (a, b) == (u, v):
            continue
        valid = np.isfinite(z)
        old = valid & (x >= a) & (x <= b)
        new = valid & (x >= u) & (x <= v)
        overlap = x[old & new]
        was = np.isin(overlap, getattr(m, side + "_fit").excluded_distances)
        now = np.isin(overlap, getattr(other, side + "_fit").excluded_distances)
        result.append(FitChange(
            letter, int(np.sum(new & ~old)), int(np.sum(old & ~new)),
            tuple(overlap[now & ~was].tolist()), tuple(overlap[was & ~now].tolist()),
        ))
    return tuple(result)


def _limits(params):
    left, right = sorted((tuple(params["upper_range"]), tuple(params["lower_range"])))
    return left[0], left[1], right[0], right[1]


def _coverage(x, z, params, complete, step):
    a, _, _, b = _limits(params)
    sel = (x >= a) & (x <= b)
    return (not np.isfinite(z[sel]).all() or np.any(np.diff(x[sel]) > 1.5 * step)
            or (complete is not None and not complete[sel].all()))


def _series(x, z, m, params, pixel_size, complete):
    step = float(np.median(np.diff(x)))
    _, lo, hi, _ = _limits(params)
    face = x[(x >= lo) & (x <= hi)]
    flags = []
    if face.size < 3 or not face[0] < m.scarp_center < face[-1]:
        flags.append("center at face boundary")
    for fit, side in ((m.upper_fit, "A"), (m.lower_fit, "B")):
        if fit.retained <= 0.8 * fit.available:
            flags.append("excluded_" + side)
        if fit.retained < 5:
            flags.append("short_" + side)
    if complete is None:
        flags.append("unknown_coverage")
    if _coverage(x, z, params, complete, step):
        flags.append("coverage")
    if m.stability:
        flags.extend(m.stability.reasons)
    if m.face_fit is not None and m.face_fit.status != "ok":
        flags.append("face_fit")
    moves = []
    rounding = 64 * np.finfo(float).eps * max(1., np.max(np.abs(z[np.isfinite(z)])))
    for probe in edge_sensitivity(x, z, m, params, pixel_size=pixel_size, complete=complete):
        trial = probe.comparison
        if not trial or not trial.ordered or not np.isfinite(trial.delta):
            reason = probe.reason or "Preview unavailable"
            if trial and not trial.ordered:
                reason = "Check surface order at C in both fits before saving."
            moves.append(Movement(None, None, (), reason))
        else:
            change = _changes(x, z, m, params, trial.expanded, trial.parameters)
            if _coverage(x, z, trial.parameters, complete, step):
                flags.append("coverage")
            pct = 100 * trial.delta / m.vertical_separation if m.vertical_separation > rounding else None
            moves.append(Movement(trial.delta, pct, change))
        yield
    if len(moves) != 8:
        raise ValueError("Preview unavailable")
    return EdgeSeries(m.vertical_separation, tuple(moves), tuple(dict.fromkeys(flags)))


def stability_steps(distance, elevation, original, parameters, trial, *, pixel_size=None, complete=None):
    """Yield after each test for the GUI, then return the paired read-only report.

    Use the two measurements already on screen. Never optimize, move a center,
    or reuse a delta relative to the wrong baseline. Missing tests stay missing.
    """
    x, z = _profile_array(distance), _profile_array(elevation)
    if complete is not None:
        complete = _coverage_array(complete)
    if (x.ndim != 1 or x.size < 3 or z.shape != x.shape or not np.isfinite(x).all()
            or not np.all(np.diff(x) > 0) or not np.isfinite(z).any()
            or (complete is not None and complete.shape != x.shape)):
        raise ValueError("The profile needs a finite increasing axis and a valid center.")
    if not trial.ordered:
        raise ValueError("Check surface order at C in both fits before saving.")
    other, options = trial.expanded, trial.parameters
    if (parameters.get("scarp_center") not in (None, original.scarp_center)
            or other.scarp_center != original.scarp_center or other.method != original.method
            or options["scarp_center"] != original.scarp_center
            or any(parameters.get(k) != options.get(k) for k in set(parameters) | set(options)
                   if k not in ("upper_range", "lower_range", "scarp_center"))):
        raise ValueError("The measurement changed. Reopen the comparison.")
    before = yield from _series(x, z, original, parameters, pixel_size, complete)
    after = yield from _series(x, z, other, options, pixel_size, complete)
    peaks = peak_review(x, z, parameters, options)
    return WindowAudit(before, after, _changes(x, z, original, parameters, other, options),
                       _limits(parameters)[1:3] != _limits(options)[1:3], bool(peaks.outside))
