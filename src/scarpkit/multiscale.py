"""Read-only sensitivity checks. No reference heights or identifiers are used."""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .morphometry import SurfaceFit, _coverage_array, _fit_surface_at_x0, _profile_array

# Experimental screening factors. These are not confidence levels.
_SIGNAL_FACTOR = 2.5
_OUTSIDE_FACTOR = 3.0


@dataclass(frozen=True)
class FlankReview:
    """Signed changes of Vs at one, two and three outward steps."""

    changes: tuple[float | None, ...]
    shift_alert: bool = False
    gradient_alert: bool = False
    contrast: tuple[float, ...] = ()
    exterior_count: int = 0
    omissions: tuple[str, ...] = ()
    gradient_reason: str = ""
    gradient_marginal: bool = False

    @property
    def alert(self):
        return self.shift_alert or self.gradient_alert

    @property
    def supported(self):
        return None not in self.changes[:2]

    @property
    def gradient_supported(self):
        return bool(self.contrast) and self.exterior_count >= 3


@dataclass(frozen=True)
class ScaleReview:
    step: float
    center: float
    threshold: float | None
    upper: FlankReview
    lower: FlankReview
    order_ok: bool = True
    status: str = "ok"
    fit_se: float | None = None
    joint: bool = False

    @property
    def alert(self):
        return self.upper.alert or self.lower.alert

    @property
    def marginal(self):
        """A borderline slope contrast remains visible even if both sides are covered."""
        return self.upper.gradient_marginal or self.lower.gradient_marginal

    @property
    def evaluable(self):
        return self.status == "ok" and any(
            side.supported or side.gradient_supported
            for side in (self.upper, self.lower)
        )

    @property
    def all_checks_available(self):
        return (
            self.complete
            and self.upper.gradient_supported
            and self.lower.gradient_supported
        )

    @property
    def complete(self):
        return self.status == "ok" and all(
            v is not None for side in (self.upper, self.lower) for v in side.changes
        )


@dataclass(frozen=True)
class _Projection:
    fit: SurfaceFit
    height: float
    se: float
    weights: np.ndarray
    start: int
    mad: float
    scatter: float
    ss_x: float
    correlation: float


def _projection(x, z, lo, hi, c, method):
    """Centered OLS weights with zero weights where the robust fit rejected points."""
    dx, dz = x[lo:hi], z[lo:hi]
    line, se = _fit_surface_at_x0(dx, dz, c, method)
    keep = ~np.isin(dx, line.excluded_distances)
    centered = dx[keep] - line.x_mean
    weights = np.zeros_like(dx)
    weights[keep] = 1 / line.retained + (c - line.x_mean) * centered / (
        centered @ centered
    )
    residual = dz - line.elevation_at(dx)
    mad = 1.4826 * np.median(np.abs(residual - np.median(residual)))
    scatter = np.sqrt(np.sum(residual[keep] ** 2) / (line.retained - 2))
    core = residual.copy()
    core[~keep] = 0.0
    energy = core @ core
    rho = max(0.0, float((core[:-1] @ core[1:]) / energy)) if energy > 0 else 0.0
    return _Projection(
        line,
        float(line.elevation_at(c)),
        se,
        weights,
        lo,
        float(mad),
        float(scatter),
        float(centered @ centered),
        rho,
    )


def _change_scale(original, shifted):
    """Account for common samples. A noise proxy, conditional on fixed exclusions."""
    a, b = original, shifted
    lo = min(a.start, b.start)
    hi = max(a.start + len(a.weights), b.start + len(b.weights))
    delta = np.zeros(hi - lo)
    for side, sign in ((a, 1), (b, -1)):
        first = side.start - lo
        delta[first : first + len(side.weights)] += sign * side.weights
    return float(a.mad * np.sqrt(delta @ delta))


def _consistent(pair):
    return bool(
        pair
        and pair[0] * pair[1] > 0
        and abs(pair[0] - pair[1]) <= 0.25 * max(map(abs, pair))
    )


def _confirmed(changes, threshold, full, scales=(0.0, 0.0, 0.0), outside=0.0):
    # Do not rely on the farthest pair when the other side lacks support.
    for i in range(2 if full else 1):
        first, second = changes[i : i + 2]
        if first is None or second is None:
            continue
        if (
            abs(first) > threshold / 2
            and abs(second) > threshold
            and (first > 0) == (second > 0)
            and (abs(second) > _SIGNAL_FACTOR * scales[i + 1] or outside * second < 0)
        ):
            return True
    return False


def _gradients(x, z, c, base, lag, sign):
    """Project only the slope contrast about the fitted centroid. Never refit Vs."""
    lo = base.start
    hi = lo + base.fit.available
    xs, zs = x[lo:hi], z[lo:hi]
    if len(xs) - 2 * lag < 8:
        return ()

    def impact(k):
        slope = np.median((zs[k:] - zs[:-k]) / (xs[k:] - xs[:-k]))
        return float(sign * (slope - base.fit.slope) * (c - base.fit.x_mean))

    return impact(lag), impact(2 * lag)


def _exterior(residuals, count):
    """Require agreement of all held-out residual signs, independent of their size."""
    r = np.asarray(residuals[:count])
    if len(r) < 3 or not (np.all(r > 0) or np.all(r < 0)):
        return 0.0
    return float(np.median(r))


def _variance_factor(base):
    """Positive lag-one approximation capped by the retained sample count."""
    rho = base.correlation
    return min(base.fit.retained, (1 + rho) / max(1.0e-12, 1 - rho))


def _slope_check(side, base, exterior, threshold, outside_noise, sustained):
    pair = side.contrast
    corroborated = bool(
        _consistent(pair)
        and exterior * pair[0] < 0
        and abs(exterior) >= outside_noise
        and (side.omissions.count("retention") >= 2 or sustained)
    )
    if not corroborated:
        return False, False, False
    effect = min(map(abs, pair))
    candidate = effect > max(threshold / 2, 3 * base.se)
    # Only adjust the sustained exterior trend. Repeated loss of support
    # has its own evidence, and the joint test is evaluated separately.
    marginal = False
    if candidate and side.omissions.count("retention") < 2:
        # Approximate the extra spread of the projection due to correlated
        # samples. This is a screening margin, not a confidence interval.
        margin = base.se * np.sqrt(_variance_factor(base) - 1.0)
        marginal = bool(effect <= threshold / 2 + margin)
    return bool(candidate and not marginal), True, marginal


def review_window_scales(
    distance,
    elevation,
    upper_range,
    lower_range,
    center,
    *,
    method="robust",
    window_shift=None,
    pixel_size=None,
    complete=None,
    stability_tolerance=0.20,
):
    """Screen outward shifts and projection sensitivity to local gradients at C.

    Pass the measured center, including when the initial pick was automatic.
    Use the original axis, linear units and fit method. No pick is changed.
    Inadequate support gives missing values, never zero changes. The gradient
    check needs an evenly sampled axis, integer lags and data beyond the
    nominal window. The screens share samples and are not significance tests.
    """
    x = _profile_array(distance)
    z = _profile_array(elevation)
    c = float(center)
    original_center = c
    if (
        x.ndim != 1
        or x.shape != z.shape
        or len(x) < 2
        or not np.isfinite(c)
        or not np.all(np.isfinite(x))
        or np.any(np.diff(x) <= 0)
    ):
        raise ValueError(
            "Expected a finite increasing distance axis and a fixed center."
        )
    if method not in ("ols", "robust"):
        raise ValueError("Unknown surface fit.")
    windows = np.asarray([upper_range, lower_range], dtype=float)
    if (
        windows.shape != (2, 2)
        or not np.isfinite(windows).all()
        or np.any(windows[:, 0] >= windows[:, 1])
    ):
        raise ValueError("Invalid surface intervals.")
    left, right = sorted(windows, key=lambda b: b[0])
    if not left[1] <= c <= right[0] or left[1] >= right[0]:
        raise ValueError("The fixed center must be between the two windows.")
    for value in (window_shift, pixel_size):
        if value is not None and (not np.isfinite(value) or value <= 0):
            raise ValueError("Expected positive lengths.")
    if not np.isfinite(stability_tolerance) or stability_tolerance < 0:
        raise ValueError("Invalid tolerance.")
    valid = np.isfinite(z)
    if complete is not None:
        if np.shape(complete) != x.shape or np.asarray(complete).dtype.kind != "b":
            raise ValueError("Coverage must be one boolean per sample.")
        valid &= _coverage_array(complete)
    nominal = float(np.median(np.diff(x)))
    effective = max(nominal, float(pixel_size or 0))
    step = max(effective, float(window_shift or 0))
    unsupported = FlankReview((None, None, None))
    if windows[0, 0] > windows[1, 0]:
        x, z, valid, c = -x[::-1], z[::-1], valid[::-1], -c
        windows = -windows[:, ::-1]

    def missing(reason, se=None):
        return ScaleReview(
            step,
            original_center,
            None,
            unsupported,
            unsupported,
            order_ok=reason != "order",
            status=reason,
            fit_se=se,
        )

    eps = max(1.0e-8 * nominal, 8 * np.spacing(max(abs(x[0]), abs(x[-1]))))

    def continuous(a, b):
        if a < x[0] - eps or b > x[-1] + eps:
            return False
        lo = np.searchsorted(x, a - eps)
        hi = np.searchsorted(x, b + eps, side="right")
        # Include the bracketing interval if either edge falls in a gap.
        if lo and lo < len(x) and x[lo] > a + eps and x[lo] - x[lo - 1] > 1.5 * nominal:
            return False
        if (
            0 < hi < len(x)
            and x[hi - 1] < b - eps
            and x[hi] - x[hi - 1] > 1.5 * nominal
        ):
            return False
        return valid[lo:hi].all() and not np.any(np.diff(x[lo:hi]) > 1.5 * nominal)

    def projection(a, b):
        lo = int(np.searchsorted(x, a))
        hi = int(np.searchsorted(x, b, side="right"))
        if hi - lo < 10 or x[hi - 1] - x[lo] + eps < 9 * effective:
            return None, "short"
        try:
            base = _projection(x, z, lo, hi, c, method)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError):
            return None, "fit"
        if not np.isfinite([base.height, base.se, base.mad, base.scatter]).all():
            return None, "fit"
        if 5 * base.fit.retained < 4 * base.fit.available:
            return None, "retention"
        return base, ""

    if not continuous(windows[0, 0], windows[1, 1]):
        return missing("coverage")
    originals = []
    for a, b in windows:
        base, reason = projection(a, b)
        if reason:
            return missing(reason)
        originals.append(base)
    high, low = originals
    gap = high.height - low.height
    rounding = 64 * np.finfo(float).eps * max(1.0, abs(high.height), abs(low.height))
    fit_se = float(np.hypot(high.se, low.se))

    # Compare the projected signal to the variability on the observed flanks.
    # Positive adjacent correlation reduces the effective independent support.
    def roughness(base):
        return base.scatter * np.sqrt(_variance_factor(base))

    if abs(gap) <= max(
        rounding,
        _SIGNAL_FACTOR * max(fit_se, np.hypot(roughness(high), roughness(low))),
    ):
        return missing("weak", fit_se)
    if gap < -rounding:
        return missing("order", fit_se)
    threshold = float(max(rounding, gap * stability_tolerance))
    # Physical lags only when the axis supports them. Do not interpolate over gaps.
    lag = max(1, round(step / nominal)) if step <= x[-1] - x[0] else len(x) + 1
    regular = (
        lag <= len(x)
        and abs(lag * nominal - step) <= eps
        and np.all(np.abs(np.diff(x) - nominal) <= eps)
    )

    def flank(bounds, base, sign):
        a, b = bounds
        direction = -sign
        lo, hi = base.start, base.start + base.fit.available
        pad_left = -eps if lo and x[lo - 1] >= a - eps else eps
        pad_right = -eps if hi < len(x) and x[hi] <= b + eps else eps
        changes = []
        scales = []
        omissions = []
        for multiple in (1, 2, 3):
            shift = direction * multiple * step
            start, stop = a + shift, b + shift
            moved = None
            if start < x[0] - eps or stop > x[-1] + eps:
                reason = "edge"
            elif not continuous(min(a, start), max(b, stop)):
                reason = "coverage"
            else:
                moved, reason = projection(start - pad_left, stop + pad_right)
            changes.append(
                None if moved is None else (moved.height - base.height) * sign
            )
            scales.append(0.0 if moved is None else _change_scale(base, moved))
            omissions.append(reason)
        outside = []
        contrast = ()
        edge = lo if sign == 1 else hi - 1
        exterior_gap = False
        if regular:
            contrast = _gradients(x, z, c, base, lag, sign)
            for i in range(1, 6):
                idx = edge + direction * i * lag
                if idx < 0 or idx >= len(x):
                    break
                if not valid[min(idx, edge) : max(idx, edge) + 1].all():
                    exterior_gap = True
                    break
                outside.append(sign * (z[idx] - base.fit.elevation_at(x[idx])))
        reason = (
            "spacing"
            if not regular
            else "short"
            if not contrast
            else "coverage"
            if len(outside) < 3 and exterior_gap
            else "edge"
            if len(outside) < 3
            else ""
        )
        side = FlankReview(
            tuple(changes),
            contrast=contrast,
            gradient_reason=reason,
            exterior_count=len(outside),
            omissions=tuple(omissions),
        )

        # Prediction at the median exterior station includes the slope leverage.
        def pred_noise(n):
            distance = abs(x[edge] - base.fit.x_mean) + step * (1 + n) / 2
            return base.scatter * np.sqrt(
                1 + 1 / base.fit.retained + distance**2 / base.ss_x
            )

        tail = _exterior(outside, 3)
        if (
            abs(tail) <= max(threshold / 2, _OUTSIDE_FACTOR * pred_noise(3))
            or None in changes
        ):
            tail = 0.0
        return (
            side,
            scales,
            tail,
            _exterior(outside, 5),
            pred_noise(len(outside)),
            abs(_exterior(outside[-3:], 3)) > threshold / 2,
        )

    trials = [
        flank(bounds, base, sign)
        for bounds, base, sign in zip(windows, originals, (1, -1))
    ]
    full = all(None not in side.changes for side, *_ in trials)
    sides = []
    evidence = []
    for (side, scales, tail, exterior, noise, sustained), base in zip(
        trials, originals
    ):
        shift = _confirmed(side.changes, threshold, full, scales, tail)
        slope, corroborated, marginal = _slope_check(
            side, base, exterior, threshold, noise, sustained
        )
        evidence.append(corroborated)
        sides.append(
            replace(side, shift_alert=bool(shift), gradient_alert=slope, gradient_marginal=marginal)
        )
    # Both slopes may reinforce each other although neither alone crosses its gate.
    u, l = sides
    joint = False
    if any(evidence) and _consistent(u.contrast) and _consistent(l.contrast):
        pair = tuple(v + w for v, w in zip(u.contrast, l.contrast))
        joint = bool(
            min(map(abs, u.contrast + l.contrast)) > threshold / 4
            and u.contrast[0] * l.contrast[0] > 0
            and _consistent(pair)
            and min(map(abs, pair)) > max(threshold, _SIGNAL_FACTOR * fit_se)
        )
        if joint:
            u, l = (
                replace(side, gradient_alert=bool(ok), gradient_marginal=False)
                for side, ok in zip(sides, evidence)
            )
    return ScaleReview(
        step, original_center, threshold, u, l, fit_se=fit_se, joint=joint
    )
