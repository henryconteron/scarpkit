import numpy as np
import pytest

from scarpkit import measure_scarp, measurement_record_and_metrics


@pytest.mark.parametrize("reverse", [False, True])
def test_optional_face_and_physical_scale(reverse):
    x = np.linspace(-20, 20, 161)
    z = 100 + np.clip(3 - x / 2, 0, 6)
    upper, lower = (-20, -10), (10, 20)
    if reverse:
        upper, lower = lower, upper
        z = z[::-1]
    original = measure_scarp(x, z, upper, lower)
    record, metrics = measurement_record_and_metrics(
        x,
        z,
        upper,
        lower,
        unit="m",
        source="planar",
        slope_scale=2,
        fit_scarp_face=True,
    )
    assert metrics.vertical_separation == original.vertical_separation
    assert metrics.scarp_center == original.scarp_center
    assert metrics.stability == original.stability
    assert metrics.scaled_slope.angle_deg == pytest.approx(np.degrees(np.arctan(0.5)))
    assert metrics.face_fit.height == pytest.approx(6, abs=0.01)
    assert metrics.face_fit.status == "ok"
    assert record["parameters"]["slope_scale"] == 2
    assert record["metrics"]["face_fit"]["sample_count"] >= 3


def test_unresolved_options_preserve_measurement_and_json():
    x = np.arange(13.0)
    z = np.ones_like(x) * 40
    record, metrics = measurement_record_and_metrics(
        x,
        z,
        (0, 5),
        (7, 12),
        unit="m",
        source="test",
        slope_scale=50,
        fit_scarp_face=True,
    )
    assert metrics.vertical_separation == 0
    assert record["metrics"]["scaled_slope"]["angle_deg"] is None
    assert record["metrics"]["face_fit"]["height"] is None
    assert record["metrics"]["face_fit"]["status"] == "Sample spacing is too coarse between the windows"


def test_flat_face_explains_missing_height_without_losing_separation():
    x = np.arange(24.0)
    m = measure_scarp(x, np.full_like(x, 40), (0, 5), (16, 23), fit_scarp_face=True)
    assert m.face_fit.status == "No elevation change across the fitted profile"
    assert m.face_fit.height is None
    assert m.vertical_separation == m.stability.minimum == m.stability.maximum == 0


def test_irregular_spacing_and_missing_flank_values():
    x = np.cumsum(np.tile([0.2, 0.23, 0.31], 70))
    z = 150 + np.clip(20 - x * 0.8, 0, 12)
    z[8] = np.nan
    m = measure_scarp(x, z, (1, 8), (30, 43), slope_scale=1.1, fit_scarp_face=True)
    assert m.scaled_slope.angle_deg == pytest.approx(np.degrees(np.arctan(0.8)))
    a, b = m.scaled_slope.segment
    assert b[0] - a[0] >= 1.1 - 1e-10
    assert m.face_fit.height == pytest.approx(12, abs=0.05)


def test_signed_shift_reversal_despite_constant_magnitude():
    x = np.arange(11.)
    z = np.array([2.2, 1, 1, 1, -.5, 0, 0, 0, 0, 0, 0])
    st = measure_scarp(x, z, (1, 3), (7, 9), 5, method="ols").stability
    assert st.valid_combinations == 9
    assert st.minimum == pytest.approx(st.maximum)
    assert st.signed_minimum == pytest.approx(-1)
    assert st.signed_maximum == pytest.approx(1)
    assert "surface order changes with window shifts" in st.reasons


def test_numpy_ranges_and_even_full_span_are_portable():
    import json
    x = np.arange(16.)
    for span in (9, 10):
        rec, m = measurement_record_and_metrics(
            x, -x, np.array([0, 3]), np.array([12, 15]), unit="m",
            source="even", slope_scale=np.int64(span), fit_scarp_face=True,
        )
        data = json.loads(json.dumps(rec, allow_nan=False))["metrics"]["scaled_slope"]
        if span == 9:
            assert data["actual_span"] == 9
            assert m.scaled_slope.angle_deg == pytest.approx(45)
        else:
            assert data["actual_span"] is None and m.scaled_slope.angle_deg is None


@pytest.mark.parametrize("reverse", [False, True])
def test_short_slope_windows_on_long_planes(reverse):
    from scarpkit.face import scaled_slope

    x = np.arange(100_000, dtype=float) * .1
    z = 3000 - .025 * x
    result = scaled_slope(x, z[::-1] if reverse else z, .4)
    assert result.angle_deg == pytest.approx(np.degrees(np.arctan(.025)), abs=1e-8)
    assert result.sample_count == 5


def test_window_slopes_match_centered_fits_on_uneven_samples():
    from scarpkit.face import _window_slopes

    rng = np.random.default_rng(2037)
    x = np.cumsum(rng.uniform(.01, 3, size=4093))
    z = 2000 - .05 * x + rng.normal(size=x.size)
    left = rng.integers(0, x.size - 4, size=512)
    right = rng.integers(left + 4, x.size)
    actual = _window_slopes(x, z, left, right)
    for i, j, slope in zip(left, right, actual):
        xx, yy = x[i:j+1], z[i:j+1]
        ref = np.polyfit(xx - xx.mean(), yy - yy.mean(), 1)[0]
        assert slope == pytest.approx(ref, abs=1e-10)


def test_decimal_span_at_projected_origin():
    from scarpkit.face import scaled_slope

    x = 10_000 + np.arange(10) * .1
    assert scaled_slope(x, -x, .9).angle_deg == pytest.approx(45)
    assert scaled_slope(x, -x, .90001).angle_deg is None

@pytest.mark.parametrize("reverse", [False, True])
def test_slope_span_can_start_between_centered_windows(reverse):
    x = np.arange(21.)
    z = np.interp(x, [8, 13], [5, 0])
    if reverse:
        z = z[::-1]
    m = measure_scarp(x, z, (0, 4), (16, 20), slope_scale=5)
    assert m.scaled_slope.angle_deg == pytest.approx(45)
    assert m.scaled_slope.sample_count == 6
    a, b = m.scaled_slope.segment
    assert b[0] - a[0] == 5


@pytest.mark.parametrize("size", [4001, 30001])
def test_dense_gap_preserves_a_narrow_face(size):
    x = np.arange(size) * .5
    center = x[size // 2]
    z = np.interp(x, [center, center + 2], [4, 0])
    m = measure_scarp(x, z, (0, 400), (x[-1] - 400, x[-1]), fit_scarp_face=True)
    assert m.face_fit.status == "ok"
    assert m.face_fit.angle_deg == pytest.approx(np.degrees(np.arctan(2)), abs=.01)
    assert m.face_fit.height == pytest.approx(4, abs=.001)
    assert m.face_fit.sample_count >= 3


@pytest.mark.parametrize("with_stability", [True, False])
def test_reflected_dense_profile_preserves_surface_fits_and_uncertainty(with_stability):
    x = np.arange(-600, 601) * .2
    rng = np.random.default_rng(0)
    z = 250 + .015 * x + np.clip(5 - x * .23, 0, 10) + rng.normal(0, .12, len(x))
    z[75:93] += .38
    opts = dict(
        slope_scale=5, fit_scarp_face=True, elevation_sigma=.05,
        correlation_length=2, center_sigma=.5, surface_tolerance=.1,
        assess_stability=with_stability,
    )
    m = measure_scarp(x, z, (-115, -45), (40, 110), 1, **opts)
    n = measure_scarp(-x[::-1], z[::-1], (45, 115), (-110, -40), -1, **opts)
    assert m.vertical_separation == n.vertical_separation
    assert m.uncertainty == n.uncertainty
    assert m.center_uncertainty == n.center_uncertainty
    assert m.spatial_uncertainty == n.spatial_uncertainty
    assert m.surface_review == n.surface_review and m.stability == n.stability
    assert m.upper_fit.excluded_distances
    assert n.upper_fit.excluded_distances == tuple(-d for d in m.upper_fit.excluded_distances[::-1])
    assert m.upper_fit.slope == -n.upper_fit.slope
    assert m.upper_fit.x_min == -n.upper_fit.x_max
    assert m.scarp_center == -n.scarp_center
    assert m.face_fit.segment == tuple((-d, h) for d, h in n.face_fit.segment[::-1])
    assert m.scaled_slope.segment == tuple((-d, h) for d, h in n.scaled_slope.segment[::-1])


def test_tied_disjoint_steepest_zones_warn_and_choose_same_physical_center():
    x = np.arange(-30., 31.)
    z = np.interp(x, [-30, -15, -8, -5, 5, 8, 15, 30], [24, 20, 20, 14, 14, 8, 8, 8])
    a = measure_scarp(x, z, (-30, -15), (15, 30))
    b = measure_scarp(x, z[::-1], (15, 30), (-30, -15))
    assert a.scarp_center == -b.scarp_center == -6.5
    assert a.vertical_separation == b.vertical_separation
    assert a.scarp_height == b.scarp_height
    assert "multiple steepest zones" in a.stability.reasons


def test_double_step_does_not_report_extrapolated_face_height():
    x = np.arange(0, 60.5, .5)
    z = np.interp(x, [15, 19, 44, 45], [5, 1, 1, 0])
    m = measure_scarp(x, z, (0, 10), (50, 60), fit_scarp_face=True)
    assert m.vertical_separation == pytest.approx(5)
    assert m.face_fit.height is None
    assert m.face_fit.status == "Surface fits miss the face endpoints"
    assert m.face_fit.hinge_mismatch > 3 * m.face_fit.screening_scale


@pytest.mark.parametrize("seed", [0, 1, 4, 21])
def test_noisy_plane_does_not_get_a_face_height(seed):
    x = np.arange(0, 60.5, .5)
    z = -.05 * x + np.random.default_rng(seed).normal(0, .02, len(x))
    m = measure_scarp(x, z, (0, 10), (50, 60), fit_scarp_face=True)
    assert m.face_fit.height is None and m.face_fit.status != "ok"


def test_face_solver_uses_dimensionless_coordinates():
    x = np.arange(0, 60.5, .5)
    z = 200 - .01*x + np.interp(x, [20, 29], [.5, 0])
    z += np.random.default_rng(55).normal(0, .01, len(x))
    def fit(factor):
        return measure_scarp(x*factor, z*factor, (0, 10*factor), (50*factor, 60*factor),
                             fit_scarp_face=True).face_fit
    ref = fit(1)
    assert ref.status == "ok"
    for scale in (.001, 1/.3048):
        f = fit(scale)
        assert f.status == "ok"
        assert f.angle_deg == pytest.approx(ref.angle_deg, abs=1e-8)
        assert f.height / scale == pytest.approx(ref.height, abs=1e-8)


def test_wide_face_distinguishes_used_and_available_samples():
    x = np.arange(31001.)
    z = np.clip(20000-x, 0, 10000)
    f = measure_scarp(x, z, (0, 500), (30500, 31000), fit_scarp_face=True).face_fit
    assert f.status == "ok" and f.height == pytest.approx(10000)
    assert f.available_count == 10001
    assert 3 <= f.sample_count < f.available_count


@pytest.mark.parametrize("seed", [2, 3, 5])
def test_single_break_in_regional_slope_is_not_a_resolved_face(seed):
    x = np.arange(0, 60.5, .5)
    z = np.where(x < 30, -.2*(x - 30), -.05*(x - 30))
    z += np.random.default_rng(seed).normal(0, .02, len(x))
    f = measure_scarp(x, z, (0, 10), (50, 60), fit_scarp_face=True).face_fit
    assert f.height is None and f.status != "ok"
