import json

import numpy as np
import pytest

import scarpkit as sk
from scarpkit.__main__ import main


@pytest.mark.parametrize("method", ["ols", "robust"])
def test_joint_center_variance_matches_independent_matrix_and_simulation(method):
    x = np.linspace(-40, 40, 81)
    z = np.where(x < 0, 100 + 0.1 * x, 94 - 0.15 * x)
    z += 0.01 * np.sin(x)
    z[5] += 2
    parameters = {
        "upper_range": (-32, -12), "lower_range": (12, 32),
        "scarp_center": 1.0, "method": method,
        "elevation_sigma": 0.12, "correlation_length": 4,
        "center_sigma": 2.0, "assess_stability": False,
    }
    metrics = sk.measure_scarp(x, z, **parameters)
    # Independent centered design matrix for separation and slope difference.
    weights = np.zeros((2, x.size))
    for interval, fit, sign in zip(
        (parameters["upper_range"], parameters["lower_range"]),
        (metrics.upper_fit, metrics.lower_fit), (1, -1),
    ):
        take = ((x >= interval[0]) & (x <= interval[1])
                & ~np.isin(x, fit.excluded_distances))
        design = np.column_stack((np.ones(take.sum()), x[take] - 1))
        weights[:, take] = sign * np.linalg.solve(design.T @ design, design.T)
    covariance = 0.12**2 * np.exp(-abs(x[:, None] - x[None, :]) / 4)
    coefficient_covariance = weights @ covariance @ weights.T
    slope = metrics.upper_fit.slope - metrics.lower_fit.slope
    expected_variance = coefficient_covariance[0, 0] + 4 * (
        slope**2 + coefficient_covariance[1, 1]
    )
    center = metrics.center_uncertainty
    assert center.standard_error**2 == pytest.approx(expected_variance, rel=1e-12)
    assert center.position_standard_error == pytest.approx(abs(slope) * 2)
    assert center.interaction_standard_error**2 == pytest.approx(
        4 * coefficient_covariance[1, 1], rel=1e-12
    )
    signed_gap = metrics.upper_fit.elevation_at(1) - metrics.lower_fit.elevation_at(1)
    rng = np.random.default_rng(915)
    draws = rng.multivariate_normal([signed_gap, slope], coefficient_covariance, 150000)
    positions = rng.normal(0, 2, draws.shape[0])
    gap = draws[:, 0] + draws[:, 1] * positions
    assert np.std(gap) == pytest.approx(center.standard_error, rel=0.01)


def test_center_sigma_zero_parallel_surfaces_and_slope_interaction():
    x = np.arange(-40.0, 41.0)
    z = np.clip(3 - x / 2, 0, 6)
    parameters = {
        "upper_range": (-32, -12), "lower_range": (12, 32),
        "scarp_center": 0, "elevation_sigma": 0.12, "correlation_length": 4,
    }
    fixed = sk.measure_scarp(x, z, **parameters, center_sigma=0)
    assert fixed.center_uncertainty.standard_error == fixed.spatial_uncertainty.standard_error
    assert fixed.center_uncertainty.gap_probability == 1
    parallel = sk.measure_scarp(x, z, **parameters, center_sigma=2)
    assert parallel.center_uncertainty.position_standard_error == pytest.approx(0)
    assert parallel.center_uncertainty.interaction_standard_error > 0
    parameters["elevation_sigma"] = 0
    exact = sk.measure_scarp(x, z, **parameters, center_sigma=2)
    assert exact.center_uncertainty.standard_error == pytest.approx(0, abs=1e-12)


@pytest.mark.parametrize("method", ["ols", "robust"])
def test_center_unit_translation_reversal_and_gap_diagnostic(method):
    x = np.arange(-40.0, 41.0)
    z = np.where(x < 0, 100 + 0.1*x, 94 - 0.15*x)
    parameters = {
        "upper_range": (-32, -12), "lower_range": (12, 32),
        "scarp_center": 1, "elevation_sigma": 0.12, "correlation_length": 4,
        "center_sigma": 10, "assess_stability": False,
        "method": method,
    }
    result = sk.measure_scarp(x, z, **parameters)
    scale, origin = 1 / 0.3048, 100000
    converted = sk.measure_scarp(
        (x + origin) * scale, z * scale,
        (np.array([-32, -12]) + origin) * scale,
        (np.array([12, 32]) + origin) * scale,
        scarp_center=(1 + origin)*scale, elevation_sigma=0.12*scale,
        correlation_length=4*scale, center_sigma=10*scale,
        method=method,
    )
    assert converted.center_uncertainty.standard_error / scale == pytest.approx(
        result.center_uncertainty.standard_error, rel=1e-10
    )
    reverse = sk.measure_scarp(
        x, z[::-1], (12, 32), (-32, -12), scarp_center=-1,
        elevation_sigma=0.12, correlation_length=4, center_sigma=10,
        method=method,
    )
    assert reverse.center_uncertainty.standard_error == pytest.approx(result.center_uncertainty.standard_error)
    assert reverse.center_uncertainty.gap_probability == pytest.approx(result.center_uncertainty.gap_probability)
    assert 0 < result.center_uncertainty.gap_probability < 0.95
    assert result.center_uncertainty.reasons == ("95% center range crosses fit windows",)


@pytest.mark.parametrize("center_sigma", [-1, np.nan, np.inf])
def test_invalid_center_sigma(center_sigma):
    x = np.arange(-40.0, 41.0)
    with pytest.raises(ValueError, match="center_sigma"):
        sk.measure_scarp(x, x, (-32, -12), (12, 32), center_sigma=center_sigma)


def test_center_requires_explicit_independent_center_and_spatial_model():
    x = np.arange(-40.0, 41.0)
    with pytest.raises(ValueError, match="center_sigma requiere"):
        sk.measure_scarp(x, x, (-32, -12), (12, 32), center_sigma=1,
                         elevation_sigma=0.1, correlation_length=4)
    with pytest.raises(ValueError, match="center_sigma requiere"):
        sk.measure_scarp(x, x, (-32, -12), (12, 32), center_sigma=1, scarp_center=0)


def test_center_cli_replay_and_legacy_report(tmp_path):
    x = np.arange(-40.0, 41.0)
    source, output = tmp_path / "profile.csv", tmp_path / "report.json"
    np.savetxt(source, np.column_stack((x, np.clip(3-x/2, 0, 6))), delimiter=",",
               header="distance,elevation", comments="")
    main([str(source), "--upper", "-32", "-12", "--lower", "12", "32",
          "--center", "0", "--unit", "m", "--source", "synthetic",
          "--elevation-sigma", "0.12", "--correlation-length", "4",
          "--center-sigma", "2", "--surface-tolerance", "0.2", "--output", str(output)])
    report = json.loads(output.read_text(encoding="utf-8"))
    replay = sk.measure_scarp(**report["profile"], **report["parameters"])
    assert replay.center_uncertainty.standard_error == report["metrics"]["center_uncertainty"]["standard_error"]
    assert report["parameters"]["center_sigma"] == 2
    assert report["parameters"]["surface_tolerance"] == 0.2
    assert replay.surface_review.upper.projection_span == report["metrics"]["surface_review"]["upper"]["projection_span"]
    # Previously exported parameters remain a valid entry point.
    del report["parameters"]["center_sigma"]
    assert sk.measure_scarp(**report["profile"], **report["parameters"]).center_uncertainty is None
