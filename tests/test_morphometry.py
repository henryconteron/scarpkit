import numpy as np
import pytest
from scipy.special import erf

import scarpkit as sk


def test_flat_surface_scarp():
    """Valida separación vertical y altura en un escarpe sintético sobre terreno plano."""
    x = np.linspace(-50, 50, 1001)
    true_vs = 2.50
    # Perfil suavizado por difusión centrado en x = 0
    z = (true_vs / 2.0) * (1.0 - erf(x / 3.0))

    metrics = sk.measure_scarp(
        distance=x,
        elevation=z,
        upper_range=(-45, -15),
        lower_range=(15, 45),
    )

    assert np.isclose(metrics.vertical_separation, true_vs, atol=0.01)
    assert np.isclose(metrics.scarp_height, true_vs, atol=0.02)
    assert np.isclose(metrics.scarp_center, 0.0, atol=0.2)


def test_tilted_regional_slope_scarp():
    """Valida que la separación vertical se recupere correctamente en una ladera inclinada."""
    x = np.linspace(-60, 60, 1201)
    true_vs = 3.20
    regional_slope = -0.08  # Pendiente regional del 8%
    z = regional_slope * x + (true_vs / 2.0) * (1.0 - erf(x / 2.5))

    metrics = sk.measure_scarp(
        distance=x,
        elevation=z,
        upper_range=(-55, -20),
        lower_range=(20, 55),
    )

    assert np.isclose(metrics.vertical_separation, true_vs, atol=0.02)
    assert metrics.scarp_height > metrics.vertical_separation


def test_projected_surfaces_and_conditional_error():
    x = np.arange(-10.0, 11.0)
    upper = x <= -4
    lower = x >= 4
    z = 5 - x
    # Residuals orthogonal to both the intercept and slope of each fitted line.
    residuals = np.array([1.0, -2.0, 1.0, 0.0, 0.0, 0.0, 0.0])
    z[upper] = 10 + 0.2 * x[upper] + residuals
    z[lower] = -0.1 * x[lower] + 2 * residuals
    result = sk.measure_scarp(x, z, (-10, -4), (4, 10), scarp_center=1, method="ols")
    assert result.vertical_separation == pytest.approx(10.3)
    # Independent covariance-matrix calculation of Var(f_upper(1) - f_lower(1)).
    variance = 0.0
    for mask, residual_scale in [(upper, 1), (lower, 2)]:
        design = np.column_stack((np.ones(mask.sum()), x[mask]))
        cov = (
            np.linalg.inv(design.T @ design)
            * (residuals @ residuals)
            * residual_scale**2
            / 5
        )
        variance += np.array([1, 1]) @ cov @ np.array([1, 1])
    assert result.uncertainty == pytest.approx(np.sqrt(variance))


def test_manual_projection_center_keeps_measured_face_tangent():
    x = np.linspace(-20, 20, 161)
    z = -0.003 * x**2 + 2 * (1 - erf(x / 2))
    automatic = sk.measure_scarp(x, z, (-18, -8), (8, 18))
    manual = sk.measure_scarp(x, z, (-18, -8), (8, 18), scarp_center=4)
    assert manual.scarp_height == pytest.approx(automatic.scarp_height)
    assert manual.vertical_separation != pytest.approx(automatic.vertical_separation)


@pytest.mark.parametrize("intercept, expected", [(10, (6, 14)), (1, (0, 5))])
def test_center_sensitivity_is_exact_even_when_surfaces_cross(intercept, expected):
    x = np.arange(-12.0, 13.0)
    z = np.where(x <= -4, intercept + x, 0)
    result = sk.measure_scarp(x, z, (-12, -4), (4, 12), scarp_center=0, method="ols")
    assert (
        result.stability.center_range_minimum,
        result.stability.center_range_maximum,
    ) == pytest.approx(expected)


def test_center_of_planar_face_is_independent_of_scan_direction():
    x = np.arange(-20.0, 21.0)
    z = np.interp(x, [-20, -5, 5, 20], [7, 5, 0, -1])
    left, right = (-20, -8), (8, 20)
    forward = sk.measure_scarp(x, z, left, right)
    reverse = sk.measure_scarp(x, z[::-1], right, left)
    assert forward.scarp_center == reverse.scarp_center == 0
    assert forward.vertical_separation == pytest.approx(reverse.vertical_separation)


def test_invalid_geometry_and_missing_elevations():
    x = np.arange(-10.0, 11.0)
    z = -x.copy()
    z[2] = np.nan  # Missing far-field sample still leaves enough points to fit.
    measured = sk.measure_scarp(x, z, (-10, -4), (4, 10))
    assert np.isnan(measured.scarp_height)  # Face and surfaces are parallel.
    assert measured.vertical_separation == pytest.approx(0)
    with pytest.raises(ValueError, match="separados"):
        sk.measure_scarp(x, z, (-10, 1), (0, 10))
    with pytest.raises(ValueError, match="creciente"):
        sk.measure_scarp(x[::-1], z, (-10, -4), (4, 10))
    z[10] = np.nan
    with pytest.raises(ValueError, match="huecos"):
        sk.measure_scarp(x, z, (-10, -4), (4, 10))


def test_robust_surfaces_and_warning_for_contaminated_fit():
    x = np.arange(-50.0, 51.0)
    z = np.where(x < -5, 10.0, np.where(x > 5, 0.0, 5 - x))
    z[(x >= -30) & (x <= -25)] += 30
    params = (x, z, (-45, -21), (21, 45))
    robust = sk.measure_scarp(*params)
    ols = sk.measure_scarp(*params, method="ols")
    assert robust.vertical_separation == pytest.approx(10)
    assert robust.upper_fit.retained == 19
    assert robust.upper_fit.available == 25
    assert ols.vertical_separation != pytest.approx(10)
    assert robust.stability.all_sample_separation == pytest.approx(
        ols.vertical_separation
    )
    assert "many excluded samples" in robust.stability.reasons
    assert "fit sensitive to exclusions" in robust.stability.reasons
    assert robust.stability.valid_combinations == 9
    assert robust.stability.minimum == pytest.approx(10)
    assert robust.stability.maximum == pytest.approx(10)


def test_window_range_matches_independent_refits_at_fixed_center():
    x = np.arange(-30.0, 31.0)
    z = 5 * (1 - erf(x / 2)) + np.where(x < -5, 0.02 * x**2, 0)
    upper, lower = np.array([-24, -12]), np.array([8, 21])
    result = sk.measure_scarp(
        x, z, upper, lower, scarp_center=1, stability_tolerance=0.001
    )
    values = [
        sk.measure_scarp(
            x, z, upper + a, lower + b, scarp_center=1, assess_stability=False
        ).vertical_separation
        for a in (-1, 0, 1)
        for b in (-1, 0, 1)
    ]
    assert result.stability.minimum == pytest.approx(min(values))
    assert result.stability.maximum == pytest.approx(max(values))
    assert "window sensitivity" in result.stability.reasons

    custom = sk.measure_scarp(x, z, upper, lower, scarp_center=1, window_shift=2)
    values = [
        sk.measure_scarp(x, z, upper + a, lower + b, scarp_center=1,
                         assess_stability=False).vertical_separation
        for a in (-2, 0, 2)
        for b in (-2, 0, 2)
    ]
    assert custom.vertical_separation == result.vertical_separation
    assert custom.stability.step == 2
    assert custom.stability.minimum == pytest.approx(min(values))
    assert custom.stability.maximum == pytest.approx(max(values))
    with pytest.raises(ValueError, match="window_shift"):
        sk.measure_scarp(x, z, upper, lower, window_shift=0)


def test_window_shifts_at_profile_edges_and_sparse_data():
    x = np.arange(17.0)
    z = 1 - erf((x - 8) / 2)
    result = sk.measure_scarp(x, z, (0, 3), (13, 16))
    assert result.stability.valid_combinations == 4
    assert "incomplete window shifts" in result.stability.reasons
    assert "too few samples for screening" in result.stability.reasons
    assert "long extrapolation" in result.stability.reasons
    assert (
        sk.measure_scarp(x, z, (0, 3), (13, 16), assess_stability=False).stability
        is None
    )
    with pytest.raises(ValueError, match="stability_tolerance"):
        sk.measure_scarp(x, z, (0, 3), (13, 16), stability_tolerance=-1)
    with pytest.raises(ValueError, match="method"):
        sk.measure_scarp(x, z, (0, 3), (13, 16), method="unknown")
