"""Optional, conservative geometric hints. No catalogue values or existing windows as inputs."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .morphometry import _coverage_array, _fit_surface_at_x0, _profile_array, _review_surface


@dataclass(frozen=True)
class BoundaryProbe:
    """One-sided diagnostic. Each change is in Vs, with the opposite side fixed."""

    shift: float
    inner: float | None
    translated: float | None
    outer: float | None


def _probe_edges(chosen, context, x, c, step):
    """Move each side independently within the same continuous terrain segment."""
    evaluate = context
    limits = (chosen.left, chosen.right)
    if chosen.direction > 0:
        limits = limits[::-1]
    width = chosen.breaks[1] - chosen.breaks[0]
    gap = abs(chosen.projections[0] - chosen.projections[1])
    offsets = sorted(
        {int(np.floor(width * f / step + 0.5000001)) for f in (0.1, 0.2, 0.3)}
    )
    probes = []
    for index, (left, right) in enumerate(limits):
        # 'limits' runs from the upper surface to the lower surface, regardless
        # of digitising direction. The projections are in increasing x order.
        sign = -1 if right < c else 1
        base = chosen.projections[0 if sign == -1 else 1]

        def trial(start, end, base=base, index=index, original=(left, right)):
            if (
                start >= end
                or start < max(x[0], c - chosen.radius * 1.65) - step * 1e-7
                or end > min(x[-1], c + chosen.radius * 1.65) + step * 1e-7
            ):
                return None
            value, _ = evaluate(start, end)
            if value is None or value[0] == original:
                return None
            delta = (value[1] - base) * (1 if index == 0 else -1)
            return float(delta) if gap + delta > 0 else None

        side = []
        for k in offsets:
            if k == 0:
                continue
            move = sign * k * step
            inner = (left, right + move) if sign < 0 else (left + move, right)
            outer = (left + move, right) if sign < 0 else (left, right + move)
            side.append(
                BoundaryProbe(
                    float(k * step),
                    trial(*inner),
                    trial(left + move, right + move),
                    trial(*outer),
                )
            )
        probes.append(tuple(side))
    return tuple(probes)


@dataclass(frozen=True)
class WindowSuggestion:
    status: str
    center: float
    upper: tuple[float, float] | None = None
    lower: tuple[float, float] | None = None
    breaks: tuple[float, float] | None = None
    support: int = 0
    upper_spread: float | None = None
    lower_spread: float | None = None
    disagreement: bool = False
    adaptive: bool = False
    upper_probe: tuple[BoundaryProbe, ...] = ()
    lower_probe: tuple[BoundaryProbe, ...] = ()

    @property
    def can_apply(self) -> bool:
        """Independent flank lengths are experimental and require manual marking."""
        return self.status == "ok" and self.support >= 2 and not self.adaptive


@dataclass(frozen=True)
class _Candidate:
    radius: float
    breaks: tuple[float, float]
    left: tuple[float, float]
    right: tuple[float, float]
    direction: int
    projections: tuple[float, float]
    spreads: tuple[float, float]


@lru_cache(maxsize=1)
def _templates():
    # Unit-radius scan of continuous, three-segment profiles. Fit once per geometry.
    t = np.linspace(-1.0, 1.0, 65)
    one = np.arange(-26, 27) / 32
    a, b = np.meshgrid(-np.arange(1, 22) / 32, np.arange(1, 22) / 32)
    a, b = a.ravel(), b.ravel()

    def design(knots):
        h = np.maximum(t[None, :, None] - knots[:, None, :], 0.0)
        base = np.broadcast_to(
            np.column_stack((np.ones_like(t), t)), h.shape[:2] + (2,)
        )
        matrix = np.concatenate((base, h), axis=2)
        return matrix, np.linalg.pinv(matrix)

    return t, a, b, design(one[:, None]), design(np.column_stack((a, b)))


def _best(design, z):
    matrix, inverse = design
    coef = np.einsum("ijk,k->ij", inverse, z)
    residual = z - np.einsum("ijk,ik->ij", matrix, coef)
    errors = np.mean(residual**2, axis=1)
    i = int(np.argmin(errors))
    return i, coef[i], float(errors[i])


def _scan(x, z, c, radius, step, method, tolerance, *, adaptive=False, context=None):
    grid, aa, bb, single, double = _templates()
    # Interpolation only locates breaks in contiguous support. Never fit invented samples.
    y = np.interp(c + radius * grid, x, z)
    y -= y[32]
    i, coef, mse = _best(double, y)
    a, b = aa[i], bb[i]
    left, face, right = np.cumsum(coef[1:])
    contrast = min(abs(face - left), abs(face - right))
    floor = max(1.0, np.max(abs(y))) * 1e-9
    if (
        abs(face) <= floor
        or (face - left) * (face - right) <= 0
        or abs(face) <= 1.25 * max(abs(left), abs(right))
        or abs(left - right) > 0.85 * contrast
    ):
        return None, "shape"
    _, _, simple = _best(single, y)
    signal = contrast * (b - a)
    # Compare against a single kink (which also contains the straight-line model).
    if (
        simple < floor**2
        or mse > 0.40 * simple
        or signal < 7 * np.sqrt(mse)
        or max(abs(y - double[0][i] @ coef)) > 0.40 * signal
    ):
        return None, "shape"
    # Reserve another half grid cell for the quantisation of the two hinges.
    margin = max(2 * step, 0.10 * radius * (b - a)) + radius / 64
    if radius * (b - a) < 3 * step - step * 1e-7:
        return None, "short"
    breaks = float(c + radius * a), float(c + radius * b)
    # Reject two steps separated by a bench, even if a single ramp fits globally.
    # The middle 40% must sustain at least half the fitted face gradient.
    inner = np.interp(c + radius * (a + np.array([0.30, 0.70]) * (b - a)), x, z)
    if (inner[1] - inner[0]) / (face * (b - a)) < 0.20:
        return None, "shape"
    # A coarse scan can hide a one-sample step or a narrow secondary break.
    strip = slice(
        np.searchsorted(x, breaks[0] - margin - step * 1e-7),
        np.searchsorted(x, breaks[1] + margin + step * 1e-7, side="right"),
    )
    tx = (x[strip] - c) / radius
    raw = z[strip] - np.interp(c, x, z)
    model = (
        coef[0]
        + coef[1] * tx
        + coef[2] * np.maximum(tx - a, 0.0)
        + coef[3] * np.maximum(tx - b, 0.0)
    )
    if (
        len(raw) < 3
        or np.max(abs(raw - model)) > 0.40 * signal
        or np.max(abs(np.diff(raw))) > 0.45 * abs(face * (b - a))
    ):
        return None, "shape"
    limits = [(c - radius, breaks[0] - margin), (breaks[1] + margin, c + radius)]
    # Follow the physical high-to-low direction so both digitising directions
    # report the same reason when both sides fail for different reasons.
    if face > 0:
        limits.reverse()

    def evaluate(start, end):
        lo = np.searchsorted(x, start - step * 1e-7)
        hi = np.searchsorted(x, end + step * 1e-7, side="right")
        dx, dz = x[lo:hi], z[lo:hi]
        if dx.size < 10 or np.ptp(dx) < 8.999999 * step:
            return None, "short"
        # Use the same physical order as measure_scarp for its robust pilot.
        if face > 0:
            dx, dz = -dx[::-1], dz[::-1]
        origin = -c if face > 0 else c
        fit, _ = _fit_surface_at_x0(dx, dz, origin, method)
        if (
            fit.retained < max(8, 0.8 * dx.size)
            or min(abs(origin - fit.x_min), abs(origin - fit.x_max))
            > fit.x_max - fit.x_min + step * 1e-7
        ):
            return None, "unstable"
        window = float(dx[0]), float(dx[-1])
        # Check the unsmoothed flanks and their projections from disjoint halves.
        if abs(fit.slope * radius) >= 0.85 * abs(face):
            return None, "shape"
        split = _review_surface(dx, dz, window, fit, origin, np.inf)
        if split.projection_span is None or split.projection_span > 0.45 * signal:
            return None, "unstable"
        if tolerance is not None and split.projection_span > tolerance:
            return None, "tolerance"
        bounds = (-window[1], -window[0]) if face > 0 else window
        return (
            bounds,
            float(fit.elevation_at(origin)),
            float(split.projection_span),
            fit.slope,
        ), "ok"

    if context is not None:
        context.append(evaluate)
    windows, projections, spreads = [], [], []
    for start, end in limits:
        if adaptive:
            choice = _outer_window(start, end, c, x, step, radius, signal, evaluate)
            if choice is None:
                return None, "unstable"
        else:
            choice, reason = evaluate(start, end)
            if choice is None:
                return None, reason
        window, projection, spread, _ = choice
        windows.append(window)
        projections.append(projection)
        spreads.append(spread)
    if face > 0:
        windows.reverse()
        projections.reverse()
        spreads.reverse()
    direction = 1 if face > 0 else -1
    if direction * (projections[1] - projections[0]) <= 0:
        return None, "order"
    return _Candidate(
        radius, breaks, *windows, direction, tuple(projections), tuple(spreads)
    ), "ok"


def _outer_window(start, end, center, x, step, radius, signal, evaluate):
    """Test neighbouring spans outside one hinge; keep the widest corroborated one."""
    left = end < center
    edge = end if left else start
    distance = abs(edge - center)
    available = edge - x[0] if left else x[-1] - edge
    minimum = max(9 * step, distance)
    maximum = min(available, 1.65 * radius - distance, 2.5 * minimum)
    if maximum < 1.2 * minimum:
        return None
    supported = []
    previous = None
    for factor in (1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5):
        length = minimum * factor
        if length > maximum + step * 1.0e-7:
            break
        a, b = (edge - length, edge) if left else (edge, edge + length)
        value, _ = evaluate(a, b)
        if previous and value:
            separation = abs(value[1] - previous[1])
            slope_drift = abs(value[3] - previous[3]) * distance
            if (
                value[0] != previous[0]
                and max(separation, slope_drift) <= 0.15 * signal
            ):
                supported.append(value)
        previous = value
    if not supported:
        return None
    if np.ptp([v[1] for v in supported]) > 0.25 * signal:
        return None
    return supported[-1]


def _agree(p, q, step):
    if p.direction != q.direction:
        return False
    width = max(breaks[1] - breaks[0] for breaks in (p.breaks, q.breaks))
    location = max(2 * step, 0.22 * width, p.radius / 32)
    if max(abs(a - b) for a, b in zip(p.breaks, q.breaks)) > location:
        return False
    gap = min(abs(s.projections[0] - s.projections[1]) for s in (p, q))
    return max(abs(a - b) for a, b in zip(p.projections, q.projections)) <= 0.25 * gap


def suggest_windows(
    distance,
    elevation,
    center,
    *,
    method="robust",
    pixel_size=None,
    complete=None,
    surface_tolerance=None,
    independent_lengths=False,
):
    """Suggest two windows at a fixed center, or abstain with a reason code.

    The caller must confirm geomorphic continuity. Numeric cutoffs are experimental.
    Pass the coarsest native horizontal pixel size in profile units when known.
    independent_lengths=True requests a second, exploratory search only after
    the standard search abstains. Check can_apply before adopting any proposal.
    """
    x, z, c = _profile_array(distance), _profile_array(elevation), float(center)
    if (
        x.ndim != 1
        or x.shape != z.shape
        or not np.isfinite(c)
        or not np.isfinite(x).all()
        or np.any(np.diff(x) <= 0)
    ):
        raise ValueError("Expected an increasing profile and a finite center.")
    if method not in ("robust", "ols"):
        raise ValueError("Invalid surface fitting method.")
    for value in (pixel_size, surface_tolerance):
        if value is not None and (not np.isfinite(value) or value <= 0):
            raise ValueError("Pixel size and tolerance must be positive.")
    valid = np.isfinite(z)
    if complete is not None:
        if np.shape(complete) != x.shape:
            raise ValueError("Coverage and profile lengths differ.")
        valid &= _coverage_array(complete)
    if x.size < 23:
        return WindowSuggestion("short", c)
    if not x[0] < c < x[-1]:
        return WindowSuggestion("center", c)
    spacing = np.diff(x)
    nominal = float(np.median(spacing))
    step = max(nominal, pixel_size or 0.0)
    # Never bridge a missing/partial cell or an irregular jump in either direction.
    bad = np.flatnonzero(~valid[:-1] | ~valid[1:] | (spacing > 1.5 * nominal))
    if np.any((x[bad] < c) & (x[bad + 1] > c)) or not valid[np.searchsorted(x, c)]:
        return WindowSuggestion("gap", c)
    left = bad[x[bad + 1] <= c]
    right = bad[x[bad] >= c]
    section = slice(
        left[-1] + 1 if left.size else 0, right[0] + 1 if right.size else x.size
    )
    x, z = x[section], z[section]
    radius = min(c - x[0], x[-1] - c)
    if radius < 17 * step:
        return WindowSuggestion("gap" if bad.size else "short", c)
    # Search from wide to local support, with a bounded number of radii.
    count = min(48, 1 + int(np.ceil(np.log(radius / (14 * step)) / np.log(1.25))))
    radii = np.geomspace(radius, 14 * step, count)
    initial = _search(x, z, c, radii, step, method, surface_tolerance, adaptive=False)
    if not independent_lengths or initial.status not in ("unstable", "short"):
        return initial
    # Reuse the identical center, face tests and independent support limits.
    alternative = _search(
        x, z, c, radii, step, method, surface_tolerance, adaptive=True
    )
    if alternative.status == "ok" and not alternative.disagreement:
        return alternative
    return initial


def _search(x, z, c, radii, step, method, surface_tolerance, *, adaptive):
    previous = None
    matches = []
    failures = set()
    for r in radii:
        candidate, reason = _scan(
            x, z, c, r, step, method, surface_tolerance, adaptive=adaptive
        )
        if candidate and previous:
            if _agree(previous, candidate, step):
                matches.append(previous)
            else:
                failures.add("ambiguous")
        failures.add(reason)
        previous = candidate
    if not matches:
        for failure in ("ambiguous", "tolerance", "order", "unstable", "short"):
            if failure in failures:
                return WindowSuggestion(failure, c)
        return WindowSuggestion("shape", c)
    chosen = matches[0]
    if any(not _agree(chosen, other, step) for other in matches[1:]):
        return WindowSuggestion("ambiguous", c)
    upper, lower = (
        (chosen.left, chosen.right)
        if chosen.direction < 0
        else (chosen.right, chosen.left)
    )
    probes = ((), ())
    if adaptive and "ambiguous" not in failures:
        context = []
        _scan(
            x,
            z,
            c,
            chosen.radius,
            step,
            method,
            surface_tolerance,
            adaptive=True,
            context=context,
        )
        probes = _probe_edges(chosen, context[0], x, c, step)
    spans = chosen.spreads if chosen.direction < 0 else chosen.spreads[::-1]
    return WindowSuggestion(
        "ok",
        c,
        upper,
        lower,
        chosen.breaks,
        len(matches),
        *spans,
        disagreement="ambiguous" in failures,
        adaptive=adaptive,
        upper_probe=probes[0],
        lower_probe=probes[1],
    )
