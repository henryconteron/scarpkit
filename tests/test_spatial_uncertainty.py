import json

import numpy as np
import pytest

import scarpkit as sk
from scarpkit.__main__ import main


@pytest.mark.parametrize("method", ["ols", "robust"])
def test_spatial_prediction_matches_full_covariance_with_irregular_spacing(method):
    x = np.sort(np.r_[np.linspace(-40, -10, 24), np.linspace(-9, 40, 37)])
    z = 100 + np.clip(3 - x / 2, 0, 6) + 0.1 * np.sin(x)
    z[3] += 9
    z[-4] = np.nan
    upper, lower = (-35, -12), (12, 35)
    result = sk.measure_scarp(x, z, upper, lower, scarp_center=1, method=method,
                              elevation_sigma=0.2, correlation_length=8)
    weights = np.zeros(x.size)
    for interval, fit, sign in zip((upper, lower), (result.upper_fit, result.lower_fit), (1, -1)):
        take = ((x >= interval[0]) & (x <= interval[1]) & np.isfinite(z)
                & ~np.isin(x, fit.excluded_distances))
        design = np.column_stack([np.ones(take.sum()), x[take] - result.scarp_center])
        weights[take] = sign * (np.linalg.inv(design.T @ design) @ design.T)[0]
    covariance = 0.2**2 * np.exp(-np.abs(x[:, None] - x[None, :]) / 8)
    expected = np.sqrt(weights @ covariance @ weights)
    assert result.spatial_uncertainty.standard_error == pytest.approx(expected, rel=1e-12)
    plain = sk.measure_scarp(x, z, upper, lower, scarp_center=1, method=method)
    assert result.vertical_separation == plain.vertical_separation
    assert result.uncertainty == plain.uncertainty


def test_spatial_model_interpolation_units_and_translation():
    original = np.arange(-40.0, 41.0)
    z = 100 + np.clip(3 - original / 2, 0, 6) + 0.12 * np.sin(original / 3)
    results = []
    for step in (1, 0.1):
        x = np.linspace(-40, 40, round(80 / step) + 1)
        results.append(sk.measure_scarp(
            x, np.interp(x, original, z), (-32, -12), (12, 32), scarp_center=0,
            method="ols", elevation_sigma=0.12, correlation_length=4,
        ))
    coarse, dense = results
    assert coarse.uncertainty / dense.uncertainty > 3
    assert dense.spatial_uncertainty.standard_error == pytest.approx(
        coarse.spatial_uncertainty.standard_error, rel=0.05
    )
    scale = 1 / 0.3048
    converted = sk.measure_scarp(
        (original + 10000) * scale, z * scale,
        np.array([-32, -12]) * scale + 10000 * scale,
        np.array([12, 32]) * scale + 10000 * scale,
        scarp_center=10000 * scale, method="ols",
        elevation_sigma=0.12 * scale, correlation_length=4 * scale,
    )
    assert converted.spatial_uncertainty.standard_error / scale == pytest.approx(
        coarse.spatial_uncertainty.standard_error, rel=1e-10
    )


def test_shared_error_cancels_and_zero_sigma_is_supported():
    x = np.arange(-40.0, 41.0)
    z = np.clip(3 - x / 2, 0, 6)
    kwargs = {"upper_range": (-32, -12), "lower_range": (12, 32), "scarp_center": 0}
    finite = sk.measure_scarp(x, z, **kwargs, elevation_sigma=0.2, correlation_length=4)
    shared = sk.measure_scarp(x, z, **kwargs, elevation_sigma=0.2, correlation_length=1e12)
    assert shared.spatial_uncertainty.standard_error < finite.spatial_uncertainty.standard_error / 1000
    zero = sk.measure_scarp(x, z, **kwargs, elevation_sigma=0, correlation_length=4,
                            assess_stability=False)
    assert zero.spatial_uncertainty.standard_error == 0


@pytest.mark.parametrize("length", [1e12, 1e16, 1e18])
def test_almost_shared_error_keeps_small_positive_variance(length):
    x = np.arange(-40.0, 41.0)
    z = np.clip(3 - x / 2, 0, 6)
    result = sk.measure_scarp(
        x, z, (-32, -12), (12, 32), scarp_center=0, method="ols",
        assess_stability=False, elevation_sigma=0.2, correlation_length=length,
    )
    # Independent dense covariance, separating the constant common-mode term
    # to avoid losing the very small covariance differences in exp(-d/L).
    positions, weights = [], []
    for mask, sign in (( (x >= -32) & (x <= -12), 1),
                       ( (x >= 12) & (x <= 32), -1)):
        selected = x[mask]
        design = np.column_stack([np.ones(selected.size), selected])
        weights.extend(sign * np.linalg.pinv(design)[0])
        positions.extend(selected)
    positions, weights = np.array(positions), np.array(weights)
    difference = np.expm1(-abs(positions[:, None] - positions[None, :]) / length)
    variance = weights @ difference @ weights + weights.sum()**2
    assert result.spatial_uncertainty.standard_error == pytest.approx(
        0.2 * np.sqrt(variance), rel=1e-8, abs=0,
    )


def test_spatial_model_seeded_gaussian_coverage():
    # Known covariance and planar surfaces isolate propagation from interpretation.
    x = np.arange(-40.0, 41.0)
    truth = np.clip(3 - x / 2, 0, 6)
    covariance = 0.12**2 * np.exp(-np.abs(x[:, None] - x[None, :]) / 4)
    noise = np.random.default_rng(105).standard_normal((1000, x.size)) @ np.linalg.cholesky(covariance).T
    values, deviations = [], []
    for realization in noise:
        result = sk.measure_scarp(
            x, truth + realization, (-32, -12), (12, 32), scarp_center=0,
            method="ols", assess_stability=False, elevation_sigma=0.12,
            correlation_length=4,
        )
        values.append(result.vertical_separation)
        deviations.append(result.spatial_uncertainty.standard_error)
    standardized = (np.array(values) - 6) / deviations
    assert 0.92 < np.mean(abs(standardized) <= 1.96) < 0.98
    assert 0.9 < np.std(standardized) < 1.1


@pytest.mark.parametrize("parameters", [
    {"elevation_sigma": 0.1}, {"correlation_length": 2},
    {"elevation_sigma": -1, "correlation_length": 2},
    {"elevation_sigma": 1, "correlation_length": 0},
    {"elevation_sigma": np.nan, "correlation_length": 2},
    {"elevation_sigma": 1, "correlation_length": np.inf},
])
def test_spatial_model_rejects_undefined_parameters(parameters):
    x = np.arange(-40.0, 41.0)
    with pytest.raises(ValueError, match="elevation_sigma|correlation_length"):
        sk.measure_scarp(x, x, (-32, -12), (12, 32), **parameters)


def test_cli_spatial_report_replays(tmp_path):
    x = np.arange(-40.0, 41.0)
    csv, output = tmp_path / "profile.csv", tmp_path / "measurement.json"
    np.savetxt(csv, np.column_stack((x, np.clip(3-x/2, 0, 6))), delimiter=",",
               header="distance,elevation", comments="")
    main([str(csv), "--upper", "-32", "-12", "--lower", "12", "32",
          "--center", "0", "--unit", "m", "--source", "synthetic covariance",
          "--elevation-sigma", "0.12", "--correlation-length", "4", "--output", str(output)])
    report = json.loads(output.read_text(encoding="utf-8"))
    replay = sk.measure_scarp(**report["profile"], **report["parameters"])
    assert replay.spatial_uncertainty.standard_error == report["metrics"]["spatial_uncertainty"]["standard_error"]
    assert "covariance across both windows" in report["spatial_uncertainty_definition"]
