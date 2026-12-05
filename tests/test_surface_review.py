import numpy as np
import pytest

import scarpkit as sk


def test_split_projections_detect_curvature_and_keep_nominal_measurement():
    x = np.arange(-40.0, 41.0)
    z = np.where(x < 0, 6 + 0.05 * x + 0.002 * x**2, 0.05 * x)
    upper, lower = (-32, -12), (12, 32)
    options = {"method": "ols", "scarp_center": 0, "assess_stability": False}
    baseline = sk.measure_scarp(x, z, upper, lower, **options)
    result = sk.measure_scarp(x, z, upper, lower, surface_tolerance=0.2, **options)
    review = result.surface_review
    full = (x >= -32) & (x <= -12)
    near = full & (x > -22)
    far = full & (x < -22)
    nominal, near_z, far_z = [np.polyfit(x[mask], z[mask], 1)[1] for mask in (full, near, far)]
    assert (review.upper.near_samples, review.upper.far_samples) == (10, 10)
    assert review.upper.near_delta == pytest.approx(near_z - nominal)
    assert review.upper.far_delta == pytest.approx(far_z - nominal)
    assert review.upper.projection_span == pytest.approx(np.ptp([nominal, near_z, far_z]))
    assert review.upper.status == "sensitive"
    assert review.lower.projection_span == pytest.approx(0, abs=1e-12)
    assert review.lower.status == "within_tolerance"
    assert baseline.surface_review is None
    assert result.vertical_separation == baseline.vertical_separation
    assert result.uncertainty == baseline.uncertainty


def test_split_review_uses_retained_points_and_records_insufficient_support():
    x = np.arange(-14.0, 15.0)
    z = np.clip(3 - x / 2, 0, 6)
    z[x == -8] += 20
    z[x == 13] = np.nan
    result = sk.measure_scarp(x, z, (-13, -7), (7, 13), scarp_center=0, surface_tolerance=0.2)
    assert result.upper_fit.excluded_distances == (-8,)
    for surface, counts in ((result.surface_review.upper, (2, 3)),
                            (result.surface_review.lower, (3, 2))):
        assert (surface.near_samples, surface.far_samples) == counts
        assert surface.status == "insufficient_samples"
        assert surface.near_delta is None
        assert surface.far_delta is None
        assert surface.projection_span is None


def test_split_review_preserves_near_and_far_on_reversal_and_unit_conversion():
    x = np.arange(-40.0, 41.0)
    z = np.where(x < 0, 100 + 0.05 * x + 0.002 * x**2, 94 + 0.05 * x)
    options = {"scarp_center": 0, "method": "ols", "assess_stability": False}
    baseline = sk.measure_scarp(x, z, (-32, -12), (12, 32), surface_tolerance=0.2, **options)
    inverse = sk.measure_scarp(x, z[::-1], (12, 32), (-32, -12), surface_tolerance=0.2, **options)
    scale, origin = 1 / 0.3048, 100000
    converted = sk.measure_scarp(
        (x + origin) * scale, scale * z,
        (np.array([-32, -12]) + origin) * scale,
        (np.array([12, 32]) + origin) * scale,
        **{**options, "scarp_center": origin * scale}, surface_tolerance=0.2 * scale,
    )
    for name in ("near_delta", "far_delta", "projection_span"):
        expected = getattr(baseline.surface_review.upper, name)
        assert getattr(inverse.surface_review.upper, name) == pytest.approx(expected)
        assert getattr(converted.surface_review.upper, name) / scale == pytest.approx(expected, rel=1e-9)
    assert converted.surface_review.upper.status == baseline.surface_review.upper.status


@pytest.mark.parametrize("invalid", [0, -1, np.inf, np.nan])
def test_surface_tolerance_must_be_positive_and_finite(invalid):
    x = np.arange(-20.0, 21.0)
    with pytest.raises(ValueError, match="surface_tolerance"):
        sk.measure_scarp(x, x, (-18, -8), (8, 18), surface_tolerance=invalid)
