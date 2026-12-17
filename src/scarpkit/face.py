"""Optional profile-scale slope and robust, continuous three-segment face fit."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import median_filter
from scipy.optimize import least_squares


@dataclass(frozen=True)
class ScaledSlope:
    requested_span: float
    status: str = "Insufficient support at this scale"
    angle_deg: float | None = None
    segment: tuple | None = None  # two (distance, fitted elevation) endpoints
    sample_count: int = 0


@dataclass(frozen=True)
class FaceFit:
    status: str
    angle_deg: float | None = None
    height: float | None = None
    segment: tuple | None = None
    intersections: tuple | None = None
    sample_count: int = 0  # positions actually used on the face
    available_count: int = 0  # all recorded positions between fitted hinges
    residual_rmse: float | None = None
    noise_scale: float | None = None
    hinge_mismatch: float | None = None
    linear_rmse: float | None = None
    screening_scale: float | None = None
    flank_contrast: float | None = None


def _window_slopes(x, y, left, right):
    """Fit inclusive windows without subtracting nearly equal global sums.

    Group intervals by the smallest power-of-two block containing both
    endpoints. Its midpoint is inside every such interval. Sum outwards
    from that local origin so short windows stay accurate on long profiles.
    """
    levels = np.frexp(left ^ right)[1]
    slopes = np.empty(len(left))
    for level in np.unique(levels):
        idx = np.flatnonzero(levels == level)
        lo, hi = left[idx], right[idx]
        half = 1 << (int(level) - 1)
        mid = lo // (2 * half) * (2 * half) + half
        origins, row = np.unique(mid, return_inverse=True)
        row = row.ravel()
        n = hi - lo + 1

        def partial(offset, sign):
            # Padding at the end is never selected by the gather.
            col = np.arange(offset.max() + 1)
            pos = np.minimum(origins[:, None] + sign * col, len(x) - 1)
            dx = x[pos] - x[origins, None]
            dy = y[pos] - y[origins, None]

            def totals(v):
                return np.cumsum(v, axis=1)[row, offset]

            return totals(dx), totals(dy), totals(dx * dx), totals(dx * dy)

        # The point at mid contributes zero to all four centered sums.
        a = partial(mid - lo, -1)
        sx, sy, sxx, sxy = (u + v for u, v in zip(a, partial(hi - mid, 1)))
        slopes[idx] = (sxy - sx * sy / n) / (sxx - sx * sx / n)
    return slopes


def scaled_slope(x, z, span):
    """Largest absolute local regression slope after a five-sample median.

    Windows must lie inside the face and cover at least the requested distance
    and five measured positions. Use actual distances, including irregular grids.
    """
    span = float(span)
    if len(x) < 5:
        return ScaledSlope(span)
    tol = 8 * np.finfo(float).eps * max(1., abs(x[0]), abs(x[-1]), span)
    if span > x[-1] - x[0] + tol:
        return ScaledSlope(span)
    x = x - (origin := x[0])
    tol = max(tol, np.finfo(float).eps * 32 * max(1.0, x[-1]))
    # Anchor at each endpoint in turn. A centre between samples is valid
    # and an irregular grid can yield different windows from each direction.
    starts = np.arange(len(x) - 4)
    ends = np.maximum(starts + 4, np.searchsorted(x, x[starts] + span - tol))
    valid = ends < len(x)
    left, right = starts[valid], ends[valid]
    ends = np.arange(4, len(x))
    starts = np.minimum(ends - 4, np.searchsorted(x, x[ends] - span + tol, side="right") - 1)
    # Forward windows form a prefix, so their starts index 'right'.
    valid = (starts >= 0) & (starts < len(right))
    starts, ends = starts[valid], ends[valid]
    extra = right[starts] != ends
    if extra.any():
        left = np.concatenate((left, starts[extra]))
        right = np.concatenate((right, ends[extra]))
    filtered = median_filter(z, size=5, mode="nearest")
    slopes = _window_slopes(x, filtered, left, right)
    i = np.argmax(abs(slopes))
    bounds = x[[left[i], right[i]]]
    window = slice(left[i], right[i] + 1)
    heights = filtered[window].mean() + slopes[i] * (bounds - x[window].mean())
    segment = tuple((float(d + origin), float(h)) for d, h in zip(bounds, heights))
    return ScaledSlope(
        float(span),
        "ok",
        float(np.degrees(np.arctan(abs(slopes[i])))),
        segment,
        int(right[i] - left[i] + 1),
    )


def fit_face(x, z, left_range, right_range, left_fit, right_fit):
    """Fit two hinges inside the gap; intersect the face with the original flank fits."""
    lo, hi = left_range[1], right_range[0]
    span = hi - lo
    face_x = x[(x >= lo) & (x <= hi)]
    if len(face_x) < 3:
        return FaceFit("Fewer than three positions between the windows")
    step = np.median(np.diff(face_x)) / span
    if not 0 < step < 0.5:
        return FaceFit("Sample spacing is too coarse between the windows")
    mask = (x >= left_range[0]) & (x <= right_range[1]) & np.isfinite(z)
    indices = np.flatnonzero(mask)
    # Preserve narrow faces. Limit the first pass on very dense profiles,
    # then restore the original samples around the inferred hinges.
    before, gap, after = np.split(indices, [
        np.searchsorted(x[indices], lo), np.searchsorted(x[indices], hi, side="right")
    ])

    def thin(part, limit):
        if len(part) <= limit:
            return part
        return part[np.linspace(0, len(part) - 1, limit, dtype=int)]

    grid = thin(gap, 1024)
    indices = np.concatenate((thin(before, 512), grid, thin(after, 512)))
    return _solve_face(x, z, indices, gap, grid, lo, hi, step, left_fit, right_fit)


def _solve_face(x, z, indices, gap, grid, lo, hi, step, left_fit, right_fit, previous=None):
    span = hi - lo
    u = (x[indices] - lo) / span
    baseline = np.median(z[indices])
    relief = float(np.ptp(z[indices]))
    if relief == 0:
        return FaceFit("No elevation change across the fitted profile")
    # Both optimizer axes are dimensionless, including optimizer tolerances.
    y = (z[indices] - baseline) / relief
    start = None
    best = np.inf
    starts = [
        (left, width)
        for left in np.linspace(0.0, 1.0 - step - 1e-5, 16)
        for width in (2 * step, 0.08, 0.20, 0.40)
    ]
    if len(gap) > 512:
        # A narrow transition can fall between all coarse starting positions.
        # Seed with a local tangent too, scored against the same data.
        gx = x[gap]
        gz = median_filter(z[gap], size=5, mode="nearest")
        gradients = np.diff(gz) / np.diff(gx)
        k = np.argmax(abs(gradients))
        slope = gradients[k]
        if all(not np.isclose(slope, line.slope) for line in (left_fit, right_fit)):
            l, r = (
                (gx[k] - lo + (line.elevation_at(gx[k]) - gz[k]) / (slope - line.slope)) / span
                for line in (left_fit, right_fit)
            )
            if 0 <= l <= 1 - step - 1e-6 and l < r <= 1:
                starts.append((l, r - l))
    for left, width in starts:
        right = min(1.0, left + max(width, step))
        yl = (left_fit.elevation_at(lo + left * span) - baseline) / relief
        yr = (right_fit.elevation_at(lo + right * span) - baseline) / relief
        t = np.clip((u - left) / (right - left), 0.0, 1.0)
        bl, br = left_fit.slope * span / relief, right_fit.slope * span / relief
        est = (
            yl * (1 - t)
            + yr * t
            + bl * np.minimum(u - left, 0)
            + br * np.maximum(u - right, 0)
        )
        score = np.sum(abs(est - y))
        if score < best:
            best = score
            start = [
                bl,
                br,
                yl,
                yr,
                left,
                np.clip((right - left - step) / (1 - left - step), 0, 1),
            ]

    def pieces(p):
        left, v = p[4:]
        right = left + step + (1 - left - step) * v
        t = np.clip((u - left) / (right - left), 0.0, 1.0)
        return right, t, np.minimum(u - left, 0), np.maximum(u - right, 0)

    def residual(p):
        bl, br, yl, yr, _, _ = p
        _, t, dl, dr = pieces(p)
        return yl * (1 - t) + yr * t + bl * dl + br * dr - y

    def jacobian(p):
        bl, br, yl, yr, left, v = p
        right, t, dl, dr = pieces(p)
        m = (yr - yl) / (right - left)
        middle = (u >= left) & (u <= right)
        jl = -bl * (u < left) - m * (1 - t) * middle
        jr = -br * (u > right) - m * t * middle
        return np.column_stack(
            (dl, dr, 1 - t, t, jl + (1 - v) * jr, (1 - left - step) * jr)
        )

    # Residual of each interior observation against its two neighbours.
    # Normalise for unequal spacing under equal independent vertical errors.
    fraction = (u[1:-1] - u[:-2]) / (u[2:] - u[:-2])
    second = (y[1:-1] - ((1 - fraction) * y[:-2] + fraction * y[2:]))
    second /= np.sqrt(1 + fraction**2 + (1 - fraction)**2)
    noise = 1.4826 * np.median(abs(second - np.median(second)))
    tol = max(float(noise), 0.001)
    seeds = [start]
    if previous is not None:
        # The baseline and relief can change when dense samples are restored.
        prior, prior_baseline, prior_relief = previous
        seed = prior.copy()
        seed[:2] *= prior_relief / relief
        seed[2:4] = (prior[2:4] * prior_relief + (prior_baseline - baseline)) / relief
        seeds.append(seed)

    def solve(seed):
        return least_squares(
            residual, seed, jac=jacobian, x_scale="jac", loss="soft_l1",
            f_scale=tol, max_nfev=100,
            bounds=([-np.inf] * 4 + [0.0, 0.0], [np.inf] * 4 + [1.0 - step - 1e-6, 1.0]),
        )

    # Compare the starts on exactly the same observations and loss scale.
    result = min((solve(seed) for seed in seeds), key=lambda fit: (not fit.success, fit.cost))
    _, _, yl, yr, left, _ = result.x
    right = pieces(result.x)[0]
    a, b = lo + left * span, lo + right * span
    if previous is None and len(grid) < len(gap):
        first, last = np.searchsorted(x[grid], [a, b])
        start_index = grid[max(0, first - 2)]
        end_index = grid[min(len(grid) - 1, last + 2)]
        local = gap[(gap >= start_index) & (gap <= end_index)]
        if len(local) <= 8192:
            refined = np.union1d(indices, local)
            return _solve_face(
                x, z, refined, gap, grid, lo, hi, step, left_fit, right_fit,
                previous=(result.x, baseline, relief),
            )
    used = x[indices]
    # Ignore only floating-point roundoff at endpoints, not grid spacing.
    eps = 32 * np.finfo(float).eps * max(abs(lo), abs(hi), span)
    on_face = (used >= a - eps) & (used <= b + eps)
    n = int(np.count_nonzero(on_face))
    available = int(np.count_nonzero((x[gap] >= a - eps) & (x[gap] <= b + eps)))
    counts = dict(sample_count=n, available_count=available)
    if not result.success or b <= a:
        return FaceFit("The face fit did not converge", **counts)
    if n < 3:
        return FaceFit("Fewer than three positions on the fitted face", **counts)
    zl, zr = float(yl * relief + baseline), float(yr * relief + baseline)
    m = (zr - zl) / (b - a)
    residual_rmse = float(np.sqrt(np.mean(result.fun[on_face]**2)) * relief)
    mismatch = float(max(abs(left_fit.elevation_at(a) - zl), abs(right_fit.elevation_at(b) - zr)))
    design = np.column_stack((np.ones(len(u)), u))
    linear = design @ np.linalg.lstsq(design, y, rcond=None)[0]
    linear_rmse = float(np.sqrt(np.mean((linear - y)**2)) * relief)
    # A single break in regional slope can imitate a face almost parallel
    # to one flank. Compare their elevation changes over the fitted span.
    contrast = float(min(abs((m - line.slope) * (b - a)) for line in (left_fit, right_fit)))
    diagnostics = dict(
        **counts, residual_rmse=residual_rmse, noise_scale=float(noise * relief), flank_contrast=contrast,
        hinge_mismatch=mismatch, linear_rmse=linear_rmse, screening_scale=tol * relief,
    )
    angle = float(np.degrees(np.arctan(abs(m))))
    segment = ((float(a), zl), (float(b), zr))
    # Conservative experimental screens, not a test of geological origin.
    # A sloping plane can have substantial total relief without a scarp.
    if linear_rmse <= 1.5 * tol * relief:
        return FaceFit("Profile consistent with a single slope", segment=segment, **diagnostics)
    if mismatch > 3 * tol * relief:
        return FaceFit("Surface fits miss the face endpoints", angle, None, segment, **diagnostics)
    if contrast <= 3 * tol * relief:
        return FaceFit("Face indistinguishable from a flank", angle, None, segment, **diagnostics)
    intersections = []
    for line in (left_fit, right_fit):
        if np.isclose(m, line.slope):
            return FaceFit("Face parallel to a fitted surface", angle, None, segment, **diagnostics)
        dx = (line.elevation_at(a) - zl) / (m - line.slope)
        intersections.append((float(a + dx), float(zl + m * dx)))
    if (
        len(intersections) == 2
        and lo - eps <= intersections[0][0] < intersections[1][0] <= hi + eps
    ):
        height = abs(intersections[1][1] - intersections[0][1])
        if height <= 3 * tol * relief:
            return FaceFit("Face height below noise threshold", angle, None, segment, **diagnostics)
        return FaceFit("ok", angle, height, segment, tuple(intersections), **diagnostics)
    return FaceFit("No supported face intersections", angle, None, segment, **diagnostics)
